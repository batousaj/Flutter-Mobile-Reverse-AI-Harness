import { useCallback, useEffect, useState } from 'react';
import { storage } from '../lib/storage';

const MIDDLE_MIN = 560;

/** A width the user drags with a handle on one edge of the panel; remembered per key. */
export function useResizable(key: string, initial: number, min: number, max: number, edge: 'right' | 'left' = 'right') {
  // Never squeeze the middle column below MIDDLE_MIN: the other panel's width counts too.
  const room = () => {
    const others = [...document.querySelectorAll<HTMLElement>('[data-resizable]')]
      .filter((el) => el.dataset.resizable !== key)
      .reduce((sum, el) => sum + el.getBoundingClientRect().width, 0);
    return window.innerWidth - others - MIDDLE_MIN;
  };
  const clamp = (w: number) => Math.min(max, Math.max(min, Math.round(w)));
  const [value, setValue] = useState(() => clamp(Number(storage.get(key, String(initial))) || initial));

  const save = useCallback((w: number) => {
    setValue(w);
    storage.set(key, String(w));
  }, [key]);

  // A saved width can be too wide for a smaller window: shrink it to fit, on load and on resize.
  useEffect(() => {
    const fit = () => setValue((w) => Math.max(min, Math.min(w, room())));
    fit();
    window.addEventListener('resize', fit);
    return () => window.removeEventListener('resize', fit);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, min]);

  const onPointerDown = (e: React.PointerEvent<HTMLElement>) => {
    e.preventDefault();
    const startX = e.clientX;
    const startW = value;
    const move = (ev: PointerEvent) =>
      save(Math.max(min, Math.min(room(), clamp(startW + (ev.clientX - startX) * (edge === 'right' ? 1 : -1)))));
    const up = () => {
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      document.body.classList.remove('resizing');
    };
    document.body.classList.add('resizing');
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
  };

  return { value, attrs: { 'data-resizable': key }, handle: { onPointerDown, onDoubleClick: () => save(initial) } };
}
