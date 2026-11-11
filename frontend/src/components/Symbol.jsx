const drawings = {
  home: (
    <>
      <path d="m3 10 9-7 9 7v10H14v-6h-4v6H3z" />
    </>
  ),
  discover: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="m16 8-2.5 5.5L8 16l2.5-5.5z" />
    </>
  ),
  search: (
    <>
      <circle cx="10.5" cy="10.5" r="6.5" />
      <path d="m16 16 5 5" />
    </>
  ),
  library: (
    <>
      <path d="M4 4v16M9 4v16m5-16 6 15" />
    </>
  ),
  person: (
    <>
      <circle cx="12" cy="7" r="4" />
      <path d="M4 21c0-9 16-9 16 0" />
    </>
  ),
  bell: (
    <>
      <path d="M5 16h14l-2-4V8a5 5 0 0 0-10 0v4zM9 20h6" />
    </>
  ),
  play: <path d="m8 4 13 8-13 8z" fill="currentColor" stroke="none" />,
  pause: (
    <>
      <path d="M8 5v14m8-14v14" strokeWidth="4" />
    </>
  ),
  previous: (
    <>
      <path d="M5 5v14m14-14L7 12l12 7z" fill="currentColor" />
    </>
  ),
  next: (
    <>
      <path d="M19 5v14M5 5l12 7-12 7z" fill="currentColor" />
    </>
  ),
  shuffle: (
    <>
      <path d="M3 6h3c5 0 6 12 11 12h4m-4-4 4 4-4 4M3 18h3c2 0 3-2 4-4m4-4c1-2 2-4 4-4h3m-4-4 4 4-4 4" />
    </>
  ),
  repeat: (
    <>
      <path d="M4 10V7h16l-4-4m4 11v3H4l4 4M4 7l4-4m12 14-4 4" />
    </>
  ),
  heart: <path d="M12 21 3 12C-2 5 8-1 12 6c4-7 14-1 9 6z" />,
  queue: (
    <>
      <path d="M3 5h16M3 11h13M3 17h8m5-3 6 4-6 4z" />
    </>
  ),
  volume: (
    <>
      <path d="M3 9h4l5-5v16l-5-5H3zM16 8q4 4 0 8m3-11q7 7 0 14" />
    </>
  ),
  more: (
    <>
      <circle cx="4" cy="12" r="1" fill="currentColor" />
      <circle cx="12" cy="12" r="1" fill="currentColor" />
      <circle cx="20" cy="12" r="1" fill="currentColor" />
    </>
  ),
  close: <path d="m5 5 14 14M19 5 5 19" />,
  down: <path d="m5 9 7 7 7-7" />,
  music: (
    <>
      <path d="M10 17V4l10-2v13M10 7l10-2" />
      <ellipse cx="6" cy="18" rx="4" ry="3" />
      <ellipse cx="16" cy="16" rx="4" ry="3" />
    </>
  ),
  alert: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 6v7m0 4v1" />
    </>
  ),
};
export function Symbol({ name, ...props }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="24"
      height="24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      {drawings[name] ?? drawings.music}
    </svg>
  );
}
