import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Button } from './Button';
import { StatCard } from './Card';
import { CodeBlock } from './CodeBlock';
import { DataTable } from './DataTable';
import { Dialog } from './Dialog';
import { TextField } from './Field';
import { Switch } from './Switch';

describe('UI primitives', () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

  it('blocks repeat clicks while a button is pending', () => {
    const onClick = vi.fn();
    render(<Button pending onClick={onClick}>Save</Button>);
    const button = screen.getByRole('button', { name: 'Save' });
    fireEvent.click(button);
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute('aria-busy', 'true');
    expect(onClick).not.toHaveBeenCalled();
  });

  it('connects a field to its label and error message', () => {
    render(<TextField label="Email" error="Enter a valid email." />);
    const input = screen.getByLabelText('Email');
    expect(input).toHaveAttribute('aria-invalid', 'true');
    expect(input).toHaveAccessibleDescription('Enter a valid email.');
  });

  it('reports the next switch value', () => {
    const onChange = vi.fn();
    render(<Switch label="Exact cache" checked={false} onCheckedChange={onChange} />);
    fireEvent.click(screen.getByRole('switch', { name: 'Exact cache' }));
    expect(onChange).toHaveBeenCalledWith(true);
  });

  it('distinguishes a missing value from zero', () => {
    render(<><StatCard label="Latency" value={null} context="ms" /><StatCard label="Failures" value="0" context="24 h" /></>);
    expect(screen.getByText('No data')).toBeInTheDocument();
    expect(screen.getByText('0')).toBeInTheDocument();
  });

  it('labels table cells for the stacked mobile layout', () => {
    render(<DataTable caption="Keys" rows={[{ id: '1', name: 'ci' }]} rowKey={(r) => r.id} columns={[{ id: 'name', header: 'Name', cell: (r) => r.name }]} />);
    expect(screen.getByRole('cell', { name: 'ci' })).toHaveAttribute('data-label', 'Name');
  });

  it('opens as a modal and closes when asked', () => {
    // jsdom does not implement the modal methods.
    const showModal = vi.fn(function (this: HTMLDialogElement) { this.open = true; });
    const close = vi.fn(function (this: HTMLDialogElement) { this.open = false; });
    Object.assign(HTMLDialogElement.prototype, { showModal, close });
    const view = (open: boolean) => <Dialog open={open} title="Revoke key" onClose={() => undefined} actions={null}>Sure?</Dialog>;
    const { rerender } = render(view(true));
    expect(showModal).toHaveBeenCalledOnce();
    rerender(view(false));
    expect(close).toHaveBeenCalledOnce();
  });

  it('reports copy success and failure', async () => {
    const writeText = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('denied'));
    vi.stubGlobal('navigator', { clipboard: { writeText } });
    render(<CodeBlock label="curl" code="curl localhost" />);
    fireEvent.click(screen.getByRole('button', { name: 'Copy' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Copied' })).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: 'Copied' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Copy failed' })).toBeInTheDocument());
    expect(writeText).toHaveBeenCalledWith('curl localhost');
  });
});
