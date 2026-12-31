// Bộ icon vector Lucide và minh họa/biểu đồ SVG chạy đồng bộ trên cả Web và Android.
import {
  AlertCircle,
  ArrowLeft,
  Calendar,
  Check,
  CheckSquare,
  ChevronRight,
  Clock,
  Edit3,
  FileText,
  Filter,
  Folder,
  Heart,
  Home,
  Inbox,
  Layers,
  LayoutGrid,
  LogOut,
  MessageCircle,
  MessageSquare,
  Moon,
  Plus,
  RefreshCw,
  Save,
  Search,
  Settings,
  Shield,
  Sparkles,
  Star,
  StickyNote,
  Sun,
  Tag,
  ThumbsUp,
  Trash2,
  TrendingUp,
  User,
  Users,
  Wallet,
  X,
} from "lucide-react-native";
import type { ComponentType } from "react";
import Svg, { Circle, Path, Rect } from "react-native-svg";

type SvgIconProps = { size?: number; color?: string; strokeWidth?: number };

const MAP: Record<string, ComponentType<SvgIconProps>> = {
  alert: AlertCircle,
  back: ArrowLeft,
  calendar: Calendar,
  check: Check,
  tasks: CheckSquare,
  chevron: ChevronRight,
  clock: Clock,
  edit: Edit3,
  file: FileText,
  filter: Filter,
  folder: Folder,
  heart: Heart,
  home: Home,
  inbox: Inbox,
  layers: Layers,
  grid: LayoutGrid,
  logout: LogOut,
  comment: MessageCircle,
  message: MessageSquare,
  moon: Moon,
  plus: Plus,
  refresh: RefreshCw,
  save: Save,
  search: Search,
  settings: Settings,
  shield: Shield,
  sparkles: Sparkles,
  star: Star,
  note: StickyNote,
  sun: Sun,
  tag: Tag,
  like: ThumbsUp,
  trash: Trash2,
  chart: TrendingUp,
  user: User,
  users: Users,
  wallet: Wallet,
  close: X,
};

export type IconName = keyof typeof MAP;

export function Icon({ name, size = 18, color = "#16241F", strokeWidth = 2 }: {
  name: IconName;
  size?: number;
  color?: string;
  strokeWidth?: number;
}) {
  const Comp = MAP[name] ?? LayoutGrid;
  return <Comp size={size} color={color} strokeWidth={strokeWidth} />;
}

/** Tự chọn icon hợp ngữ cảnh theo đường dẫn hoặc tên chức năng. */
export function pickFeatureIcon(hint: string): IconName {
  const s = hint.toLowerCase();
  if (/note|ghi|memo/.test(s)) return "note";
  if (/task|todo|viec|cong/.test(s)) return "tasks";
  if (/expense|money|chi|tieu|budget|hoa|don/.test(s)) return "wallet";
  if (/feedback|post|gop|bai|news|tin|feed/.test(s)) return "message";
  if (/comment|binh|luan|reply/.test(s)) return "comment";
  if (/vote|support|like|ung|thich|tim/.test(s)) return "like";
  if (/meet|room|lich|phong|cal|event|book/.test(s)) return "calendar";
  if (/group|team|nhom|phong-ban/.test(s)) return "layers";
  if (/user|member|profile|nhan-vien|ho-so|customer|khach/.test(s)) return "users";
  if (/asset|device|thiet-bi|item|kho|product|san-pham/.test(s)) return "folder";
  if (/report|stat|thong-ke/.test(s)) return "chart";
  return "grid";
}

/** Minh họa SVG tối giản cho trạng thái trống, tự đổi màu theo bộ màu app. */
export function EmptyIllustration({ accent, soft, line }: { accent: string; soft: string; line: string }) {
  return (
    <Svg width={72} height={60} viewBox="0 0 72 60" fill="none">
      <Rect x={8} y={10} width={56} height={40} rx={10} fill={soft} stroke={line} strokeWidth={1.5} />
      <Rect x={16} y={20} width={26} height={6} rx={3} fill={accent} fillOpacity={0.35} />
      <Rect x={16} y={31} width={40} height={5} rx={2.5} fill={accent} fillOpacity={0.2} />
      <Circle cx={56} cy={14} r={8} fill={accent} />
      <Path d="M56 10.8v6.4M52.8 14h6.4" stroke="#FFFFFF" strokeWidth={1.8} strokeLinecap="round" />
    </Svg>
  );
}
