// PNG bytes of a captured page with the page's own sRGB colors. On a Mac, Electron's toPNG() converts the pixels to
// the display's color profile (and tags them with it): #ff0000 came out #ea3323 in every frame ffmpeg read. The raw
// bitmap holds the true sRGB values, so the PNG is encoded again from it, untagged, which every reader treats as sRGB.
const { nativeImage } = require("electron");

module.exports = (image) => {
  const { width, height } = image.getSize();
  return nativeImage.createFromBitmap(image.toBitmap(), { width, height }).toPNG();
};
