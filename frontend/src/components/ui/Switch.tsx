'use client';

import styles from './ui.module.css';

type SwitchProps = {
  label: string;
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  disabled?: boolean;
};

export function Switch({ label, checked, onCheckedChange, disabled }: SwitchProps) {
  return (
    <button type="button" role="switch" aria-checked={checked} disabled={disabled} className={styles.switch} onClick={() => onCheckedChange(!checked)}>
      <span className={styles.track} aria-hidden="true"><span className={styles.thumb} /></span>
      {label}
    </button>
  );
}
