import Link from 'next/link';
import type { ComponentProps } from 'react';
import { cx } from './cx';
import styles from './ui.module.css';

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';

type ButtonProps = ComponentProps<'button'> & {
  variant?: ButtonVariant;
  /** Disables the button and announces that work is in progress. */
  pending?: boolean;
};

export function Button({ variant = 'primary', pending = false, disabled, className, type = 'button', ...props }: ButtonProps) {
  return (
    <button
      {...props}
      type={type}
      disabled={disabled || pending}
      aria-busy={pending || undefined}
      className={cx(styles.button, styles[variant], className)}
    />
  );
}

export function LinkButton({ variant = 'primary', className, ...props }: ComponentProps<typeof Link> & { variant?: ButtonVariant }) {
  return <Link {...props} className={cx(styles.button, styles[variant], className)} />;
}
