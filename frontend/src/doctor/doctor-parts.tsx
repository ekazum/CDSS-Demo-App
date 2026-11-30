/* The parts the doctor's screens share. */
import type { ReactNode } from 'react';
import { Link, useParams, useRouteLoaderData } from 'react-router';
import { DemoPaths } from '../demo-paths';
import { DemoTexts, type DemoTextKey } from '../demo-texts';
import { box, card, chip, smallLabel } from '../parts';
import type { CaseView, SectionView, StepView } from './demo-api';
import { RiskFormat } from './risk-format';
import { VisitOrder, type SurveyData } from './visit-order';

// one column, as wide as a phone screen
export const column = 'mx-auto flex w-full max-w-md flex-col gap-3.5';
// the column beside it on a wide window; it stays in view while the other scrolls
export const aside = 'flex flex-col gap-3.5 max-lg:hidden lg:sticky lg:top-5 lg:max-h-[calc(100vh-2.5rem)] lg:overflow-y-auto';

const arrow = 'flex size-11 items-center justify-center rounded-full border text-xl leading-none';

// an arrow of the top line: the way to a neighbouring visit, or its place when there is none or it is not open yet
function VisitArrow({ to, label, sign }: { to?: string; label: string; sign: string }) {
	return to
		? <Link to={to} aria-label={label} title={label} className={`${arrow} border-line bg-white text-primary hover:border-primary`}>{sign}</Link>
		: <span role="link" aria-label={label} aria-disabled="true" className={`${arrow} border-transparent text-field`}>{sign}</span>;
}

// a visit screen's top line: the way back, and which visit of the survey it shows; with pager, the arrows to the visits beside it
export function TopLine({ to, back, rowId, pager = false }: { to: string; back: string; rowId: number; pager?: boolean }) {
	const { survey, cases } = useRouteLoaderData('frame') as SurveyData;
	const { token = '' } = useParams();
	const visit = VisitOrder.visit(cases, rowId);
	// (a neighbour's address, when there is one and it is open)
	const way = (item: CaseView | undefined) => item && VisitOrder.open(survey, item) ? DemoPaths.patient(token, item.row_id) : undefined;
	return (
		<div className="flex items-center justify-between gap-2">
			<Link to={to} className="py-3 text-[15px] font-medium text-primary hover:text-primary-dark">← {back}</Link>
			{visit && (
				<div className="flex items-center gap-1.5">
					{pager && <VisitArrow to={way(VisitOrder.before(cases, rowId))} label={DemoTexts.get('visit.previous')} sign="‹" />}
					<span className={chip}>{DemoTexts.fill('visit.label', { position: visit.position, total: cases.length })}</span>
					{pager && <VisitArrow to={way(VisitOrder.after(cases, rowId))} label={DemoTexts.get('visit.next')} sign="›" />}
				</div>
			)}
		</div>
	);
}

// the sections of the ED visit record known at the outset
export function Presentation({ sections }: { sections: SectionView[] }) {
	return (
		<>
			{sections.map(section => (
				<section key={section.display_name} className={card}>
					<h2 className={`m-0 ${smallLabel}`}>{section.display_name}</h2>
					<div className="text-[15px] leading-normal whitespace-pre-line">{section.text ?? DemoTexts.get('step.noData')}</div>
				</section>
			))}
		</>
	);
}

const kindWords: Record<StepView['kind'], DemoTextKey> = { acquire: 'step.acquire', pick: 'step.pick', send: 'step.send', consult: 'step.consult', stop: 'step.stop' };

// one step of the journey: its name, its result, its members and the risk after it
export function StepCard({ step }: { step: StepView }) {
	return (
		<article className={card}>
			<div className="flex items-center gap-2.5">
				<div className="flex size-7 shrink-0 items-center justify-center rounded-full bg-primary text-sm font-semibold text-white">{step.index}</div>
				<div className="flex min-w-0 flex-1 flex-col gap-0.5">
					<div className={smallLabel}>{DemoTexts.get(kindWords[step.kind])}</div>
					<h2 className="m-0 text-base font-semibold">{step.display_name}</h2>
				</div>
				<div className="shrink-0 text-[13px] text-soft">{DemoTexts.fill('step.risk', { risk: RiskFormat.percent(step.probs_after) })}</div>
			</div>
			{step.text !== null && <div className="text-sm leading-normal whitespace-pre-line">{step.text}</div>}
			{step.kind === 'acquire' && step.text === null && <div className="text-sm text-soft">{DemoTexts.get('step.noData')}</div>}
			{step.members?.map(member => (
				<div key={member.display_name} className="flex flex-col gap-0.5 text-sm leading-normal">
					<div className="font-medium">{member.display_name}</div>
					<div className="whitespace-pre-line text-soft">{member.text ?? DemoTexts.get('step.noData')}</div>
				</div>
			))}
		</article>
	);
}

// a predicted risk as a percentage, under its target's name
export function RiskValue({ target, probs, note }: { target: string; probs: number[]; note?: ReactNode }) {
	return (
		<section className={`${box} flex items-center justify-between gap-3`}>
			<div className="flex flex-col gap-1">
				<div className={smallLabel}>{DemoTexts.fill('risk.predicted', { target })}</div>
				{note && <div className="text-[13px] text-soft">{note}</div>}
			</div>
			<div className="text-[32px] leading-none font-semibold text-primary-dark">{RiskFormat.percent(probs)}</div>
		</section>
	);
}

const scores = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];

// one question with its ten score buttons; chosen is the stored score, when there is one, and error the form check's message
export function ScoreRow({ name, question, hint, low, high, chosen, error }: {
	name: string;
	question: string;
	hint: string;
	low: string;
	high: string;
	chosen?: number;
	error?: string;
}) {
	return (
		<div className={card} role="radiogroup" aria-labelledby={`${name}-question`} aria-describedby={error ? `${name}-error` : undefined}>
			<div id={`${name}-question`} className="text-base leading-snug font-semibold">{question}</div>
			<div className="text-sm leading-normal text-soft">{hint}</div>
			<div className="grid grid-cols-5 gap-2 xl:grid-cols-10">
				{scores.map(score => (
					<label key={score}>
						<input type="radio" name={name} value={score} defaultChecked={chosen === score} className="peer sr-only" />
						<span className="flex h-11 cursor-pointer items-center justify-center rounded-lg border border-muted bg-white text-[15px] font-semibold text-ink peer-checked:border-primary peer-checked:bg-primary peer-checked:text-white peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-primary">{score}</span>
					</label>
				))}
			</div>
			<div className="flex justify-between gap-3 text-xs text-soft">
				<span>{low}</span>
				<span>{high}</span>
			</div>
			{error && <div id={`${name}-error`} className="text-sm font-medium text-note-ink">{error}</div>}
		</div>
	);
}
