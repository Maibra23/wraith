import { placeChartImages } from "@/lib/export/pdf-generator";

test("a chart is replaced in a copy whose elements belong to another window", () => {
  const html = '<div data-export-viz><svg width="1130"></svg></div>';
  const original = document.createElement("div");
  original.innerHTML = html;

  const iframe = document.createElement("iframe");
  document.body.appendChild(iframe);
  const copyDoc = iframe.contentDocument!;
  copyDoc.body.innerHTML = html;
  const copied = copyDoc.querySelector("[data-export-viz]")!;
  expect(copied instanceof HTMLElement).toBe(false);

  const canvas = { toDataURL: () => "data:image/png;base64,AAAA" } as unknown as HTMLCanvasElement;
  const containers = original.querySelectorAll<HTMLElement>("[data-export-viz]");
  placeChartImages(copyDoc, copyDoc.body, containers, new Map([[containers[0], canvas]]));

  expect(copied.querySelector("svg")).toBeNull();
  expect(copied.querySelector("img")!.style.width).toBe("100%");
});
