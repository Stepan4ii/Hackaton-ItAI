import { useEffect, useRef } from "react";
import { drawMap } from "./map.js";

export default function MapCanvas({model, minute, congestedEdgeIds, theme}) {
  const canvasRef = useRef(null);
  const stateRef = useRef({model, minute, congestedEdgeIds, theme});
  stateRef.current = {model, minute, congestedEdgeIds, theme};

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const draw = () => drawMap(canvas, stateRef.current);
    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(canvas);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (canvasRef.current) drawMap(canvasRef.current, {model, minute, congestedEdgeIds});
  }, [model, minute, congestedEdgeIds, theme]);

  return (
    <canvas
      ref={canvasRef}
      className="map-canvas"
      role="img"
      aria-label="Road network with station stock, closed roads, detours and van positions"
    />
  );
}
