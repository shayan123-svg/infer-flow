'use client';

import { useState, type ReactNode } from 'react';
import { Badge, DemoBadge } from '@/components/ui/Badge';
import { StatCard } from '@/components/ui/Card';
import { DataTable } from '@/components/ui/DataTable';
import { Choice } from './Choice';
import styles from '../marketing.module.css';

type Tab = 'overview' | 'gateway' | 'providers' | 'routing' | 'caching' | 'usage' | 'logs';

const TABS: ReadonlyArray<{ id: Tab; label: string }> = [
  { id: 'overview', label: 'Overview' }, { id: 'gateway', label: 'Gateway' }, { id: 'providers', label: 'Providers' },
  { id: 'routing', label: 'Routing' }, { id: 'caching', label: 'Caching' }, { id: 'usage', label: 'Usage analytics' }, { id: 'logs', label: 'Logs' },
];

type Row = { id: string; cells: string[] };

function Table({ caption, headers, rows }: { caption: string; headers: string[]; rows: string[][] }) {
  const columns = headers.map((header, i) => ({ id: header, header, cell: (row: Row) => row.cells[i] }));
  return <DataTable caption={caption} columns={columns} rows={rows.map((cells) => ({ id: cells[0], cells }))} rowKey={(row) => row.id} />;
}

const SCREENS: Record<Tab, ReactNode> = {
  overview: (
    <div className={styles.stats}>
      <StatCard label="Gateway" value="Ready" context="Database and Redis reachable" />
      <StatCard label="Requests" value="2,400" context="Last 24 hours" />
      <StatCard label="Failures" value="18" context="Last 24 hours" />
    </div>
  ),
  gateway: <Table caption="Endpoints" headers={['Path', 'Purpose']} rows={[['POST /v1/chat/completions', 'Inference'], ['GET /health/ready', 'Readiness']]} />,
  providers: <Table caption="Providers" headers={['Name', 'Type', 'State']} rows={[['Primary', 'openai_compatible', 'Enabled'], ['Local', 'ollama', 'Enabled'], ['Backup', 'openrouter', 'Disabled']]} />,
  routing: <Table caption="Policies" headers={['Name', 'Strategy', 'Version']} rows={[['balanced', 'balanced', '3'], ['batch-jobs', 'cheapest', '1']]} />,
  caching: <Table caption="Cache switches" headers={['Cache', 'State']} rows={[['Exact', 'On'], ['Similarity', 'Off']]} />,
  usage: <Table caption="Usage by source" headers={['Source', 'Tokens', 'Estimated cost']} rows={[['provider_reported', '1,790,000', '$4.07'], ['estimated', '60,000', '$0.13']]} />,
  logs: <Table caption="Recent requests" headers={['Request', 'Status', 'Cache', 'Latency']} rows={[['sample-01', 'completed', 'miss', '712 ms'], ['sample-02', 'completed', 'exact_hit', '6 ms'], ['sample-03', 'failed', 'miss', '30,004 ms']]} />,
};

export function ConsolePreview() {
  const [tab, setTab] = useState<Tab>('overview');
  return (
    <section id="console" className={styles.panel} aria-labelledby="console-title">
      <h2 id="console-title" className={styles.heading}>Your entire AI infrastructure. One console.</h2>
      <div className={styles.toolbar}>
        <Badge>Design preview: console screens are in development</Badge>
        <DemoBadge />
      </div>
      <div className={styles.window}>
        <Choice legend="Screen" value={tab} onChange={setTab} options={TABS} />
        <div>{SCREENS[tab]}</div>
      </div>
    </section>
  );
}
