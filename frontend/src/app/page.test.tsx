import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import Home from './page';

describe('InferFlow landing page', () => {
  afterEach(() => cleanup());

  it('tells the story in nine sections', () => {
    render(<Home />);
    for (const name of [
      /your ai infrastructure/i, /running it efficiently/i, /one integration/i, /security built into/i,
      /intelligently routed/i, /why pay twice/i, /every token goes/i, /one console/i, /build smarter/i,
    ]) {
      expect(screen.getByRole('heading', { name })).toBeInTheDocument();
    }
  });

  it('shows the SVG gateway when 3D is not available', () => {
    render(<Home />);
    expect(screen.getAllByRole('img', { name: /from your application into the gateway/i }).length).toBeGreaterThan(0);
  });

  it('updates the selected model when routing settings change', () => {
    render(<Home />);
    const section = within(document.getElementById('routing')!);
    fireEvent.click(section.getByRole('radio', { name: 'Quality first' }));
    expect(section.getByText('sample-large')).toBeInTheDocument();
    fireEvent.change(section.getByRole('slider'), { target: { value: '400' } });
    expect(section.getByText(/no eligible model/i)).toBeInTheDocument();
  });

  it('shows a cache miss continuing to a model', () => {
    render(<Home />);
    const section = within(document.getElementById('caching')!);
    fireEvent.click(section.getByRole('radio', { name: 'Cache miss' }));
    expect(section.getByRole('img', { name: /cache miss/i })).toBeInTheDocument();
  });

  it('labels sample data and claims no hosted service', () => {
    render(<Home />);
    expect(screen.getAllByText('Illustrative demo data')).toHaveLength(2);
    expect(document.body.textContent).not.toMatch(/api\.inferflow\.com|InferFlow Cloud/);
  });

  it('only links to pages that exist', () => {
    render(<Home />);
    const internal = screen.getAllByRole('link').map((a) => a.getAttribute('href')!).filter((h) => h.startsWith('/') && !h.startsWith('/#'));
    for (const href of internal) expect(['/', '/docs', '/docs/quickstart', '/overview']).toContain(href);
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  });
});
