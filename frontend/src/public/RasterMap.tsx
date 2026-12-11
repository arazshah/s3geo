import { useEffect, useRef, useState } from "react";
import L from "leaflet";
export default function RasterMap({
  url,
  bounds,
  name,
}: {
  url: string;
  bounds?: unknown;
  name: string;
}) {
  const ref = useRef<HTMLDivElement>(null),
    [failed, setFailed] = useState(false);
  const extent =
    Array.isArray(bounds) &&
    bounds.length === 4 &&
    bounds.every((x) => typeof x === "number" && Number.isFinite(x))
      ? (bounds as number[])
      : null;
  const key = extent?.join(",");
  useEffect(() => {
    if (!ref.current || !key) return;
    const [west, south, east, north] = key.split(",").map(Number);
    const rectangle: L.LatLngBoundsExpression = [
      [south, west],
      [north, east],
    ];
    const map = L.map(ref.current, { attributionControl: false });
    L.imageOverlay(url, rectangle)
      .on("error", () => setFailed(true))
      .addTo(map);
    map.fitBounds(rectangle);
    return () => {
      map.remove();
    };
  }, [url, key]);
  return (
    <>
      {extent ? (
        <div
          ref={ref}
          className="result-map"
          role="region"
          aria-label={name + " raster extent map"}
        />
      ) : (
        <img
          className="raster-preview"
          alt={"Raster preview of " + name}
          src={url}
          onError={() => setFailed(true)}
        />
      )}
      <p className="small">
        Downsampled grayscale preview with transparent nodata.{" "}
        {extent
          ? "Placed at the reported WGS84 bounds; projected source pixels may be approximate within the extent."
          : "No WGS84 extent was reported; image pixels are shown without a map overlay."}
      </p>
      {failed && (
        <p role="alert">
          Raster preview is unavailable. Download the original for inspection.
        </p>
      )}
    </>
  );
}
