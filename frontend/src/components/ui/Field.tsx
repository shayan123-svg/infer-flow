import { useId, type ComponentProps, type ReactNode } from 'react';
import styles from './ui.module.css';

type FieldMeta = { label: string; hint?: string; error?: string };
type ControlProps = { id: string; className: string; 'aria-invalid'?: true; 'aria-describedby'?: string };

function Field({ label, hint, error, children }: FieldMeta & { children: (control: ControlProps) => ReactNode }) {
  const id = useId();
  const messageId = `${id}-message`;
  const message = error ?? hint;

  return (
    <div className={styles.field}>
      <label className={styles.label} htmlFor={id}>{label}</label>
      {children({
        id,
        className: styles.control,
        'aria-invalid': error ? true : undefined,
        'aria-describedby': message ? messageId : undefined,
      })}
      {message && <p id={messageId} className={error ? styles.error : styles.hint}>{message}</p>}
    </div>
  );
}

export function TextField({ label, hint, error, ...props }: FieldMeta & Omit<ComponentProps<'input'>, 'id' | 'className'>) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(control) => <input {...props} {...control} />}
    </Field>
  );
}

export function SelectField({ label, hint, error, ...props }: FieldMeta & Omit<ComponentProps<'select'>, 'id' | 'className'>) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(control) => <select {...props} {...control} />}
    </Field>
  );
}
