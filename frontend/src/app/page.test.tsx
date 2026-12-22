import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import Home from './page';

vi.mock('@/components/landing/ImmersiveLanding', () => ({
  default: () => <div data-testid="immersive-scene" />,
}));

vi.mock('@/components/landing/capabilities', () => ({
  supportsWebGL: () => false,
  prefersReducedMotion: () => true,
}));

describe('InferFlow landing page', () => {
  beforeEach(() => {
    Element.prototype.scrollIntoView = vi.fn();
  });
  afterEach(() => cleanup());

  it('renders all five story sections with jump controls', () => {
    render(<Home />);
    const nav = screen.getByRole('navigation', { name: 'Story chapters' });
    for (const label of [
      '01: Hero',
      '02: Provider Connection',
      '03: Security',
      '04: Intelligent Routing',
      '05: One API',
    ]) {
      expect(within(nav).getByRole('button', { name: `Section ${label}` })).toBeInTheDocument();
    }
    expect(screen.getByRole('heading', { level: 1, name: /one endpoint\./i })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 2, name: /provider connection/i })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 2, name: /security at every request/i })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 2, name: /intelligent routing/i })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 2, name: /one api\./i })).toBeInTheDocument();
    expect(screen.getByText(/bring every provider together/i)).toBeInTheDocument();
    expect(screen.getByText(/not just connected\. intelligently routed\./i)).toBeInTheDocument();
  });

  it('marks the chosen section as current and scrolls to it', () => {
    render(<Home />);
    const routing = screen.getByRole('button', { name: 'Section 04: Intelligent Routing' });
    fireEvent.click(routing);
    expect(routing).toHaveAttribute('aria-current', 'step');
    expect(Element.prototype.scrollIntoView).toHaveBeenCalled();
    expect(document.activeElement).toHaveAttribute('id', 'routing-title');
  });

  it('shows the OpenAI-compatible SDK snippet and BYOK dashboard preview', () => {
    render(<Home />);
    const dash = screen.getByRole('region', { name: 'InferFlow dashboard preview' });
    expect(dash).toBeInTheDocument();
    const code = screen.getByLabelText('Python integration example');
    expect(code).toHaveTextContent('base_url="https://api.inferflow.com/v1"');
    expect(code).toHaveTextContent('api_key="INFERFLOW_API_KEY"');
    expect(code).toHaveTextContent('model="auto"');
    expect(within(dash).getByText('BYOK')).toBeInTheDocument();
    expect(dash).toHaveTextContent('Metadata only');
    expect(screen.getByRole('link', { name: /view live status/i })).toHaveAttribute('href', '/overview');
  });

  it('shows security safeguards and honest BYOK deployment choices', () => {
    render(<Home />);
    const safeguards = screen.getByRole('list', { name: 'Security safeguards' });
    expect(safeguards).toHaveTextContent('AES-256-GCM at rest');
    expect(safeguards).toHaveTextContent('Zero raw prompt storage');
    expect(screen.getByText(/never returned to the browser after submission/i)).toBeInTheDocument();
    expect(screen.getByText(/InferFlow Cloud:/i)).toBeInTheDocument();
    expect(screen.getByText(/Self-Hosted:/i)).toBeInTheDocument();
    expect(screen.getByText(/never owns or resells provider billing credits/i)).toBeInTheDocument();
    const routing = screen.getByRole('list', { name: 'Routing policy signals' });
    expect(routing).toHaveTextContent('Cost');
    expect(routing).toHaveTextContent('Fallback');
  });

  it('renders static fallback poster without WebGL and links to live status', () => {
    render(<Home />);
    expect(screen.queryByTestId('immersive-scene')).not.toBeInTheDocument();
    expect(screen.getByRole('img', { name: /inferflow gateway visual/i })).toHaveAttribute(
      'src',
      '/images/inferflow-hero-poster.jpg',
    );
    const statusLinks = screen.getAllByRole('link').filter((link) => link.getAttribute('href') === '/overview');
    expect(statusLinks.length).toBeGreaterThanOrEqual(4);
  });

  it('does not include fake signup forms', () => {
    render(<Home />);
    expect(screen.queryByRole('link', { name: /sign up|start free|join|get started/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  });
});
