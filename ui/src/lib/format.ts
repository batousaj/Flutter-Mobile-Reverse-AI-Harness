export const money = (v: number | null | undefined) => (v == null ? '—' : `$${Number(v).toFixed(2)}`);

export const duration = (s: number | null | undefined) => {
  if (s == null) return '';
  return s >= 60 ? `${Math.floor(s / 60)}m ${Math.round(s % 60)}s` : `${Math.round(s)}s`;
};

export const ago = (t: string | number | null | undefined) => {
  if (!t) return '';
  const d = (Date.now() - new Date(t).getTime()) / 1000;
  if (d < 60) return 'just now';
  if (d < 3600) return `${Math.floor(d / 60)}m ago`;
  if (d < 86400) return `${Math.floor(d / 3600)}h ago`;
  return `${Math.floor(d / 86400)}d ago`;
};

export const gb = (bytes: number | null) => (bytes ? `${(bytes / 1e9).toFixed(1)} GB` : '—');
