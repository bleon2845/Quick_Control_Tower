import "@/shared/ui/q-loader.css";

type RefreshBarProps = {
  active: boolean;
};

/** Línea de 2 px en el borde superior. Si no está activa, no ocupa espacio. */
export function RefreshBar({ active }: RefreshBarProps) {
  if (!active) return null;

  return (
    <div className="qct-refresh" aria-hidden="true">
      <div className="qct-refresh-seg" />
    </div>
  );
}
