import {
  Activity,
  FlaskConical,
  History,
  LayoutDashboard,
  MessageSquareText,
  PlusCircle,
  Scale,
  Search,
  Settings,
  Share2,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react';

export const NAV_GROUPS = [
  {
    id: 'workspace',
    label: 'Command Workspace',
    shortLabel: 'Workspace',
    items: [
      {
        key: 'dashboard',
        label: 'Dashboard',
        path: '/',
        icon: LayoutDashboard,
      },
      {
        key: 'ask',
        label: 'Ask MemoryMesh',
        path: '/ask',
        icon: MessageSquareText,
      },
      {
        key: 'add-memory',
        label: 'Add Memory',
        path: '/add-memory',
        icon: PlusCircle,
      },
      {
        key: 'explorer',
        label: 'Memory Explorer',
        path: '/explorer',
        icon: Search,
      },
    ],
  },
  {
    id: 'intelligence',
    label: 'Memory Intelligence',
    shortLabel: 'Intelligence',
    items: [
      {
        key: 'graph',
        label: 'Memory Graph',
        path: '/graph',
        icon: Share2,
      },
      {
        key: 'conflicts',
        label: 'Conflict Center',
        path: '/conflicts',
        icon: ShieldAlert,
      },
      {
        key: 'timeline',
        label: 'Memory Timeline',
        path: '/timeline',
        icon: History,
      },
      {
        key: 'decisions',
        label: 'Decision History',
        path: '/decisions',
        icon: Scale,
      },
    ],
  },
  {
    id: 'demonstration',
    label: 'Lab & Benchmarks',
    shortLabel: 'Benchmarks',
    items: [
      {
        key: 'demo',
        label: 'Live Demo Lab',
        path: '/demo',
        icon: FlaskConical,
        badge: 'Isolated',
      },
      {
        key: 'evaluation',
        label: 'Evaluation',
        path: '/evaluation',
        icon: TrendingUp,
      },
    ],
  },
  {
    id: 'system',
    label: 'System Diagnostics',
    shortLabel: 'System',
    items: [
      {
        key: 'status',
        label: 'System Status',
        path: '/status',
        icon: Activity,
      },
      {
        key: 'settings',
        label: 'Settings',
        path: '/settings',
        icon: Settings,
      },
    ],
  },
];

export const NAV_ITEMS = NAV_GROUPS.flatMap((group) => group.items);
