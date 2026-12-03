import {
  Activity,
  History,
  LayoutDashboard,
  PlusCircle,
  Search,
  Settings,
  Share2,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';

export const NAV_ITEMS = [
  {
    key: 'dashboard',
    label: 'Dashboard',
    path: '/',
    icon: LayoutDashboard,
    phase: 'Phase 2',
    implemented: true,
  },
  {
    key: 'add-memory',
    label: 'Add Memory',
    path: '/add-memory',
    icon: PlusCircle,
    phase: 'Phase 3',
    implemented: true,
  },
  {
    key: 'explorer',
    label: 'Memory Explorer',
    path: '/explorer',
    icon: Search,
    phase: 'Phase 2',
    implemented: true,
  },
  {
    key: 'graph',
    label: 'Memory Graph',
    path: '/graph',
    icon: Share2,
    phase: 'Phase 2',
    implemented: true,
  },
  {
    key: 'conflicts',
    label: 'Conflict Center',
    path: '/conflicts',
    icon: ShieldAlert,
    phase: 'Phase 2',
    implemented: true,
  },
  {
    key: 'timeline',
    label: 'Memory Timeline',
    path: '/timeline',
    icon: History,
    phase: 'Phase 2',
    implemented: true,
  },
  {
    key: 'ask',
    label: 'Ask MemoryMesh',
    path: '/ask',
    icon: Sparkles,
    phase: 'Phase 5',
    implemented: false,
  },
  {
    key: 'status',
    label: 'System Status',
    path: '/status',
    icon: Activity,
    phase: 'Phase 1',
    implemented: true,
  },
  {
    key: 'settings',
    label: 'Settings',
    path: '/settings',
    icon: Settings,
    phase: 'Phase 6',
    implemented: false,
  },
];

export const FUTURE_PAGE_SPECS = {
  ask: {
    title: 'Ask MemoryMesh',
    subtitle: 'Conflict-aware retrieval-augmented QA grounded in verified long-term memory.',
    targetPhase: 'Phase 5 — Context-Aware Retrieval and Ask MemoryMesh',
    icon: Sparkles,
    plannedPurpose:
      'Query the combined Neo4j graph and ChromaDB vector store via Gemini to receive grounded answers that explicitly acknowledge context and unresolved conflicts.',
    plannedCapabilities: [
      'Hybrid graph + vector retrieval conditioned on active context',
      'Conflict-aware response synthesis using verified non-superseded claims',
      'Transparent citations to underlying memory nodes and timestamps',
      'Explicit uncertainty disclosure when coexisting or unresolved conflicts exist',
    ],
  },
};
