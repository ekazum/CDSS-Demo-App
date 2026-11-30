/* The parts the admin screens share. */
import { DemoTexts } from '../demo-texts';
import { smallLabel } from '../parts';

// the admin's buttons: the main one and the plain one of a screen, and the three of a table row
const button = 'inline-flex h-11 cursor-pointer items-center justify-center rounded-[10px] px-4 text-[15px] font-semibold disabled:cursor-default disabled:opacity-50';
export const adminButton = `${button} bg-primary text-white hover:bg-primary-dark`;
export const adminPlainButton = `${button} border border-primary bg-white text-primary-dark hover:border-primary-dark`;
const rowButton = 'inline-flex h-11 cursor-pointer items-center justify-center rounded-lg border bg-white px-3.5 text-sm font-medium disabled:cursor-default disabled:opacity-50';
export const rowPlainButton = `${rowButton} border-primary text-primary-dark hover:border-primary-dark`;
export const rowWarnButton = `${rowButton} border-note-ink text-note-ink`;
export const rowQuietButton = `${rowButton} border-line text-soft hover:text-ink`;
// a card of an admin screen, and the heading in it
export const panel = 'flex flex-col gap-3.5 rounded-xl border border-line bg-white p-5';
export const panelTitle = 'm-0 text-xl font-semibold';
// a field: its label, its input, and the message of its check
export const fieldLabel = 'text-[13px] font-medium text-soft';
export const fieldInput = 'h-11 rounded-lg border border-muted bg-white px-2.5 text-[15px] text-ink focus:outline-2 focus:outline-primary';
export const fieldError = 'text-sm font-medium text-note-ink';
// a table: its head cells and its body cells
export const headCell = 'border-b border-line px-3 py-2 text-left text-[13px] font-semibold whitespace-nowrap text-soft first:pl-0 last:pr-0';
export const bodyCell = 'border-b border-line px-3 py-2 first:pl-0 last:pr-0';
// a small line of explanation under a table or a form
export const note = 'text-[13px] leading-normal text-soft';

// a count above a table, under its label
export function Tile({ label, value }: { label: string; value: string }) {
	return (
		<div className="flex flex-col gap-1 rounded-xl border border-line bg-white px-5 py-4">
			<div className={smallLabel}>{label}</div>
			<div className="text-[28px] leading-tight font-semibold">{value}</div>
		</div>
	);
}

// a doctor's progress through the survey: a bar and "7 of 20"
export function ProgressBar({ rated, total }: { rated: number; total: number }) {
	const label = DemoTexts.fill('admin.of', { count: rated, total });
	const share = total === 0 ? 0 : Math.round(rated * 100 / total);
	return (
		<div className="flex items-center gap-2.5 whitespace-nowrap">
			<div role="img" aria-label={label} className="h-2 w-30 rounded-full bg-tint">
				<div className="h-2 rounded-full bg-primary" style={{ width: `${share}%` }} />
			</div>
			<div>{label}</div>
		</div>
	);
}

// the state of a doctor's personal link: valid or revoked
export function LinkState({ valid }: { valid: boolean }) {
	return (
		<span className={`rounded-full px-3 py-1.5 text-[13px] font-medium ${valid ? 'bg-tint text-primary-dark' : 'bg-note text-note-ink'}`}>
			{DemoTexts.get(valid ? 'admin.doctors.linkValid' : 'admin.doctors.linkRevoked')}
		</span>
	);
}
