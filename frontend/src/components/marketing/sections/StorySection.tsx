import type { ReactNode } from 'react';
import type { GatewayView, SectionId } from '../model/gateway';
import { GatewayDiagram } from '../visual/GatewayDiagram';
import styles from '../marketing.module.css';

type Props = {
  id: SectionId;
  view: GatewayView;
  /** The fixed 3D canvas is showing, so no inline diagram is needed. */
  immersive: boolean;
  children: ReactNode;
};

/** A dark story step: copy on one side, the gateway on the other. */
export function StorySection({ id, view, immersive, children }: Props) {
  return (
    <section id={id} data-story={id} className={styles.story} aria-labelledby={`${id}-title`}>
      <div className={styles.copy}>{children}</div>
      {!immersive && <GatewayDiagram view={view} />}
    </section>
  );
}
