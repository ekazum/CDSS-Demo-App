/* The parts every screen shares. */

export const mainButton = 'inline-flex min-h-13 cursor-pointer items-center justify-center rounded-[10px] bg-primary px-5 text-base font-semibold text-white hover:bg-primary-dark disabled:cursor-default disabled:opacity-60';
export const plainButton = 'inline-flex min-h-13 cursor-pointer items-center justify-center rounded-[10px] border border-primary bg-white px-5 text-[15px] font-semibold text-primary-dark hover:border-primary-dark disabled:cursor-default disabled:opacity-60';
export const box = 'rounded-xl border border-line bg-white px-4 py-3.5';
export const card = `${box} flex flex-col gap-2.5`;
export const smallLabel = 'text-xs font-semibold tracking-wider text-soft uppercase';
export const chip = 'rounded-full bg-tint px-3 py-1.5 text-[13px] font-medium text-primary-dark';

// a heading with the line under it: the screen's own, or a later one on the same screen
export function Heading({ title, intro, later = false }: { title: string; intro?: string; later?: boolean }) {
	const Title = later ? 'h2' : 'h1';
	return (
		<div className="flex flex-col gap-1">
			<Title className="m-0 text-2xl font-semibold">{title}</Title>
			{intro && <div className="text-sm text-soft">{intro}</div>}
		</div>
	);
}
