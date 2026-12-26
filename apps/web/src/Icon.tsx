const paths = {
  bell: "M5 10a7 7 0 0 1 14 0v5l2 3H3l2-3z M10 21h4",
  menu: "M4 5h16M4 12h16M4 19h16",
  pause: "M8 5v14M16 5v14",
  play: "M6 4l13 8-13 8z",
  layers: "M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5",
  grid: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  folder: "M2 6a2 2 0 012-2h5l3 3h8a2 2 0 012 2v9a2 2 0 01-2 2H4a2 2 0 01-2-2z M2 10h20",
  plus: "M5 12h14 M12 5v14",
  shield: "M12 2l9 4v5q0 7-9 11Q3 18 3 11V6z M8 12l3 3 5-6",
  cloud: "M6 19a5 5 0 01-1-10 7 7 0 0114 1 4.5 4.5 0 01-1 9z",
  clock: "M22 12a10 10 0 11-20 0 10 10 0 1120 0 M12 6v6l4 2",
  file: "M5 2h9l5 5v15H5z M14 2v6h5 M9 13h6 M9 17h4",
  sync: "M21 4v6h-6 M3 20v-6h6 M21 10A9 9 0 004 8 M3 14a9 9 0 0017 2",
  photo: "M3 3h18v18H3z M3 17l5-5 4 4 4-5 5 6 M10 8a1 1 0 11-2 0 1 1 0 112 0",
  exit: "M10 3H4v18h6 M9 12h12 M16 7l5 5-5 5",
  arrow: "M5 12h14 M13 6l6 6-6 6",
  lock: "M5 10h14v11H5z M8 10V7a4 4 0 018 0v3 M12 15v2",
  down: "M12 3v12 M6 9l6 6 6-6 M3 16v5h18v-5",
  moon: "M21 14A9 9 0 1110 3a9 9 0 0011 11Z",
  sun: "M17 12a5 5 0 11-10 0 5 5 0 1110 0 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1 1 M18 18l1 1 M5 19l1-1 M18 6l1-1",
};
export function Icon({ name }: { name: keyof typeof paths }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>;
}
