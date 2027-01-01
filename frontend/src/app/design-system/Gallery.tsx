'use client';

import { useState } from 'react';
import { Badge, DemoBadge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, StatCard } from '@/components/ui/Card';
import { CodeBlock } from '@/components/ui/CodeBlock';
import { DataTable, type Column } from '@/components/ui/DataTable';
import { Dialog } from '@/components/ui/Dialog';
import { SelectField, TextField } from '@/components/ui/Field';
import { SecretReveal } from '@/components/ui/SecretReveal';
import { EmptyState, ErrorState, Skeleton } from '@/components/ui/States';
import { Switch } from '@/components/ui/Switch';
import styles from './gallery.module.css';

const COLORS = ['navy-950', 'navy-900', 'navy-700', 'cream-100', 'cream-50', 'coral-500', 'coral-700', 'grey-600', 'grey-300'];

type SampleRow = { id: string; model: string; status: 'completed' | 'failed'; latency: number };

const ROWS: SampleRow[] = [
  { id: 'a', model: 'sample-small', status: 'completed', latency: 412 },
  { id: 'b', model: 'sample-large', status: 'failed', latency: 1980 },
];

const COLUMNS: Column<SampleRow>[] = [
  { id: 'model', header: 'Model', cell: (row) => row.model },
  { id: 'status', header: 'Status', cell: (row) => <Badge tone={row.status === 'completed' ? 'success' : 'critical'}>{row.status}</Badge> },
  { id: 'latency', header: 'Latency (ms)', cell: (row) => row.latency, numeric: true },
];

export function Gallery() {
  const [cacheOn, setCacheOn] = useState(false);
  const [dialogOpen, setDialogOpen] = useState(false);
  const closeDialog = () => setDialogOpen(false);

  return (
    <main className={styles.page}>
      <header>
        <h1 className={styles.title}>InferFlow design system</h1>
        <DemoBadge />
      </header>

      <ul className={styles.swatches} aria-label="Color tokens">
        {COLORS.map((color) => (
          <li key={color}><span style={{ background: `var(--${color})` }} />{color}</li>
        ))}
      </ul>

      <div className={styles.row}>
        <Button>Primary</Button>
        <Button variant="secondary">Secondary</Button>
        <Button variant="ghost">Ghost</Button>
        <Button variant="danger" onClick={() => setDialogOpen(true)}>Open dialog</Button>
        <Button pending>Saving</Button>
      </div>

      <div className={styles.grid}>
        <StatCard label="Requests" value="1,284" context="Sample, last 24 hours" />
        <StatCard label="Average latency" value={null} context="Milliseconds" />
        <Card title="Form">
          <div className={styles.stack}>
            <TextField label="Display name" hint="Shown in request logs." />
            <SelectField label="Strategy" defaultValue="balanced">
              <option value="balanced">Balanced</option>
              <option value="cheapest">Cheapest</option>
            </SelectField>
            <TextField label="Base URL" error="Enter a full URL." defaultValue="localhost" />
            <Switch label="Exact cache" checked={cacheOn} onCheckedChange={setCacheOn} />
          </div>
        </Card>
      </div>

      <DataTable caption="Sample requests" columns={COLUMNS} rows={ROWS} rowKey={(row) => row.id} />

      <div className={styles.grid}>
        <EmptyState title="No providers yet" description="Add a provider to start routing requests." />
        <ErrorState message="The API could not be reached." requestId="sample-request-id" />
        <Card title="Loading"><Skeleton /></Card>
      </div>

      <CodeBlock label="Health check" code="curl http://127.0.0.1:8000/health/live" />
      <SecretReveal label="New API key (sample)" secret="ifk_sample_not_a_real_key" />

      <Dialog
        open={dialogOpen}
        title="Revoke this key?"
        onClose={closeDialog}
        actions={<><Button variant="secondary" onClick={closeDialog}>Keep key</Button><Button variant="danger" onClick={closeDialog}>Revoke key</Button></>}
      >
        <p>This preview does not change anything. In the console, clients using a revoked key stop working.</p>
      </Dialog>
    </main>
  );
}
