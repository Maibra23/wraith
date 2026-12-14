/**
 * Where to cut the captured document image into A4 pages.
 *
 * Each page ends at the lowest pixel row in its last quarter that holds no text. Text is
 * drawn dark, while card fills, borders and the page background are light, so a row with
 * no dark pixel lies between lines and cutting there keeps every line whole. When the
 * last quarter has no such row (a tall chart, say), the page is cut at full height.
 */

/** A page is filled at least this far before a break is looked for. */
const MIN_PAGE_FILL = 0.75;
/** Pixels darker than this (0-255 luminance) count as text. */
const INK_LUMINANCE = 160;
/** Rows read per getImageData call. */
const BAND_ROWS = 128;

export interface PageSlice {
  y: number;
  height: number;
}

export interface PixelSource {
  getImageData(sx: number, sy: number, sw: number, sh: number): ImageData;
}

function isQuietRow(rgba: Uint8ClampedArray): boolean {
  for (let i = 0; i < rgba.length; i += 4) {
    if (0.299 * rgba[i] + 0.587 * rgba[i + 1] + 0.114 * rgba[i + 2] < INK_LUMINANCE) {
      return false;
    }
  }
  return true;
}

/** Row test that reads the image in bands, so each band is fetched once. */
export function quietRowTester(
  source: PixelSource,
  width: number,
  imageHeight: number
): (y: number) => boolean {
  let bandStart = -1;
  let bandRows = 0;
  let data: Uint8ClampedArray | null = null;
  return (y) => {
    if (!data || y < bandStart || y >= bandStart + bandRows) {
      // The search walks upwards, so fetch the band that ends at this row
      bandStart = Math.max(0, y - BAND_ROWS + 1);
      bandRows = Math.min(BAND_ROWS, imageHeight - bandStart);
      data = source.getImageData(0, bandStart, width, bandRows).data;
    }
    const offset = (y - bandStart) * width * 4;
    return isQuietRow(data.subarray(offset, offset + width * 4));
  };
}

/** Start and height of each page, in image pixels. */
export function planPageSlices(
  imageHeight: number,
  pageHeight: number,
  rowIsQuiet: (y: number) => boolean
): PageSlice[] {
  const slices: PageSlice[] = [];
  let y = 0;
  while (y < imageHeight) {
    let end = Math.min(y + pageHeight, imageHeight);
    if (end < imageHeight) {
      const lowest = y + Math.floor(pageHeight * MIN_PAGE_FILL);
      for (let row = end; row > lowest; row--) {
        if (rowIsQuiet(row)) {
          end = row;
          break;
        }
      }
    }
    slices.push({ y, height: end - y });
    y = end;
  }
  return slices;
}
