// ============================================================================
// Side-by-Side Anisotropy Alignment (Sub-Pixel Precision)
// ============================================================================

// --- User-Configurable Parameters ---
patchRadius  = 30;         // 61x61 px window (covers multiple vesicles)
searchRadius = 25;         // Max expected shift in pixels
interpMethod = "Bilinear"; // Required for sub-pixel shifts

if (nImages == 0) exit("No image open.");

origTitle = getTitle();
getDimensions(width, height, channels, slices, frames);
halfW = floor(width / 2);

leftTitle  = "Left_Parallel_" + origTitle;
rightTitle = "Right_Perpendicular_" + origTitle;

// 1. Split Side-by-Side Image
selectWindow(origTitle);
makeRectangle(0, 0, halfW, height);
run("Duplicate...", "title=[" + leftTitle + "]");

selectWindow(origTitle);
makeRectangle(halfW, 0, halfW, height);
run("Duplicate...", "title=[" + rightTitle + "]");

selectWindow(leftTitle);  if (bitDepth() == 24) run("8-bit");
selectWindow(rightTitle); if (bitDepth() == 24) run("8-bit");

// 2. Manual Reference Selection
selectWindow(leftTitle);
setTool("point");
waitForUser("Select Reference Center", 
    "Click near the CENTER of a cluster of vesicles in the LEFT image,\n" +
    "then click OK.");

if (selectionType() != 10) exit("No point selected.");
getSelectionCoordinates(xCoords, yCoords);
x1 = round(xCoords[0]);
y1 = round(yCoords[0]);

margin = patchRadius + searchRadius + 1;
if (x1 < margin || x1 >= halfW - margin || y1 < margin || y1 >= height - margin) {
    exit("Selected point is too close to the edge (need " + margin + " px margin).");
}

// 3. Extract Template Patch from Left Channel
patchSize = 2 * patchRadius + 1;
nPixels = patchSize * patchSize;
template = newArray(nPixels);
sumT = 0;

idx = 0;
for (py = -patchRadius; py <= patchRadius; py++) {
    for (px = -patchRadius; px <= patchRadius; px++) {
        val = getPixel(x1 + px, y1 + py);
        template[idx] = val;
        sumT += val;
        idx++;
    }
}
meanT = sumT / nPixels;

denomT = 0;
for (i = 0; i < nPixels; i++) {
    template[i] -= meanT;
    denomT += template[i] * template[i];
}
if (denomT == 0) exit("Selected region has zero contrast.");

// Helper function to compute NCC at (cx, cy) in rightTitle
function calcNCC(cx, cy) {
    sumC = 0;
    for (py = -patchRadius; py <= patchRadius; py++) {
        for (px = -patchRadius; px <= patchRadius; px++) {
            sumC += getPixel(cx + px, cy + py);
        }
    }
    meanC = sumC / nPixels;
    num = 0; denomC = 0; idx = 0;
    for (py = -patchRadius; py <= patchRadius; py++) {
        for (px = -patchRadius; px <= patchRadius; px++) {
            diffC = getPixel(cx + px, cy + py) - meanC;
            num += template[idx] * diffC;
            denomC += diffC * diffC;
            idx++;
        }
    }
    if (denomC == 0) return -2.0;
    return num / sqrt(denomT * denomC);
}

// 4. Coarse Integer Search
selectWindow(rightTitle);
setBatchMode(true);

bestScore = -2.0;
bestX = x1;
bestY = y1;

for (sy = -searchRadius; sy <= searchRadius; sy++) {
    for (sx = -searchRadius; sx <= searchRadius; sx++) {
        score = calcNCC(x1 + sx, y1 + sy);
        if (score > bestScore) {
            bestScore = score;
            bestX = x1 + sx;
            bestY = y1 + sy;
        }
    }
}

// 5. Sub-Pixel Parabolic Refinement
sL = calcNCC(bestX - 1, bestY);
sR = calcNCC(bestX + 1, bestY);
sU = calcNCC(bestX, bestY - 1);
sD = calcNCC(bestX, bestY + 1);

denomX = sL - 2 * bestScore + sR;
denomY = sU - 2 * bestScore + sD;

subX = 0; subY = 0;
if (denomX != 0) subX = 0.5 * (sL - sR) / denomX;
if (denomY != 0) subY = 0.5 * (sU - sD) / denomY;

// Clamp sub-pixel offset to [-0.5, 0.5]
if (subX > 0.5) subX = 0.5; if (subX < -0.5) subX = -0.5;
if (subY > 0.5) subY = 0.5; if (subY < -0.5) subY = -0.5;

finalBestX = bestX + subX;
finalBestY = bestY + subY;
dx = x1 - finalBestX;
dy = y1 - finalBestY;

setBatchMode(false);

// 6. Log & Apply Sub-Pixel Translation
print("--- Sub-Pixel Alignment Results ---");
print("Applied shift (dx, dy): (" + d2s(dx, 3) + ", " + d2s(dy, 3) + ") px");
print("Correlation score:      " + d2s(bestScore, 4));

selectWindow(rightTitle);
run("Select None");
run("Translate...", "x=" + d2s(dx, 3) + " y=" + d2s(dy, 3) + " interpolation=" + interpMethod);
run("Green");

selectWindow(leftTitle);
run("Select None");
run("Red");

// 7. Create Merged Composite (Red + Green = Yellow)
run("Merge Channels...", "c1=[" + leftTitle + "] c2=[" + rightTitle + "] create keep ignore");
Stack.setDisplayMode("composite");
rename("Aligned_Composite_" + origTitle);
