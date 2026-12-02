import { useEffect, useRef, useState } from "react";
import { drawMap } from "./map.js";

export default function MapCanvas({model, minute, congestedEdgeIds, theme}) {
  const canvasRef = useRef(null);
  const targetsRef = useRef([]);
  const [hover, setHover] = useState(null);
  const stateRef = useRef({model, minute, congestedEdgeIds, theme});
  stateRef.current = {model, minute, congestedEdgeIds, theme};

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const draw = () => {
      targetsRef.current = drawMap(canvas, stateRef.current);
    };
    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(canvas);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    targetsRef.current = drawMap(canvas, {model, minute, congestedEdgeIds, theme});
    setHover((current) => {
      if (!current) return null;
      const target = targetsRef.current.find((item) => item.key === current.target.key);
      return target ? {...current, target} : null;
    });
  }, [model, minute, congestedEdgeIds, theme]);

  function handleMove(event) {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    let nearest = null;
    let nearestDistance = Infinity;
    for (let index = targetsRef.current.length - 1; index >= 0; index -= 1) {
      const target = targetsRef.current[index];
      const distance = Math.hypot(target.x - x, target.y - y);
      if (distance <= target.radius && distance < nearestDistance) {
        nearest = target;
        nearestDistance = distance;
      }
    }
    setHover(nearest ? {target: nearest, x, y, width: rect.width, height: rect.height} : null);
  }

  const left = hover ? Math.min(Math.max(8, hover.x + 14), Math.max(8, hover.width - 250)) : 0;
  const top = hover ? (hover.y > hover.height - 100 ? Math.max(8, hover.y - 88) : hover.y + 16) : 0;

  return (
    <>
      <canvas
        ref={canvasRef}
        className="map-canvas"
        role="img"
        aria-label="Road network with station stock, closed roads, detours and van positions"
        style={{cursor: hover ? "pointer" : "default"}}
        onMouseMove={handleMove}
        onMouseLeave={() => setHover(null)}
      />
      {hover && (
        <div className="map-tooltip" style={{left, top}}>
          <strong>{hover.target.title}</strong>
          {hover.target.lines.map((line) => <span key={line}>{line}</span>)}
          <span className="coords">{hover.target.coords}</span>
        </div>
      )}
    </>
  );
}
