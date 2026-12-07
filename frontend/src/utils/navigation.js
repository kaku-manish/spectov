import {
  BarChart3,
  Database,
  Home,
  MessageSquareText,
  PlayCircle,
  PlusCircle,
} from 'lucide-react';

export const PRIMARY_NAV_ITEMS = [
  {
    key: 'home',
    label: 'Home',
    path: '/',
    icon: Home,
  },
  {
    key: 'demo',
    label: 'Live Demo',
    path: '/demo',
    icon: PlayCircle,
  },
  {
    key: 'add-memory',
    label: 'Add Memory',
    path: '/add-memory',
    icon: PlusCircle,
  },
  {
    key: 'ask',
    label: 'Ask Memory',
    path: '/ask',
    icon: MessageSquareText,
  },
  {
    key: 'explorer',
    label: 'Memory Explorer',
    path: '/explorer',
    icon: Database,
  },
  {
    key: 'evaluation',
    label: 'Evaluation',
    path: '/evaluation',
    icon: BarChart3,
  },
];
