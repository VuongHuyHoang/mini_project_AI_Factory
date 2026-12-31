// Bộ màu (Sáng & Tối) và phong cách hình khối của app. Factory sinh file này từ đặc tả.
export const palette = {
  page: "#F3F6F5",
  line: "#D5DFDC",
  text: "#14241F",
  muted: "#4B5E57",
  accent: "#0B6B50",
  accentSoft: "#E1F2EC",
};

export const darkPalette = {
  page: "#0C1412",
  surface: "#141F1C",
  line: "#263A33",
  text: "#ECF6F2",
  muted: "#A3BDB4",
  accent: "#4ADEAC",
  accentSoft: "#143429",
};

export const stylePreset: {
  radius: number; cardRadius: number; controlHeight: number; maxWidth: number;
  borderWidth: number; shadow: boolean; density: "normal" | "compact";
} = {
  radius: 12,
  cardRadius: 16,
  controlHeight: 46,
  maxWidth: 920,
  borderWidth: 1,
  shadow: true,
  density: "normal",
};
