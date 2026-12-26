/* The rating of a case: the test decisions first, then the explanation with its three questions, and a free-text review. */
import { useState } from 'react';
import { Form, redirect, useLoaderData, useNavigation, useParams, useRouteLoaderData, type RouteObject } from 'react-router';
import { DemoPaths } from '../demo-paths';
import { DemoTexts } from '../demo-texts';
import { box, card, Heading, mainButton, smallLabel } from '../parts';
import { DemoApi, type RatingView, type SessionView } from './demo-api';
import { aside, column, Presentation, ScoreRow, StepCard, TopLine } from './doctor-parts';
import { RatingCheck } from './rating-check';
import { RatingForm } from './rating-form';
import { TemperatureFormat } from './temperature-format';
import { VisitOrder, type SurveyData } from './visit-order';

type Loaded = { session: SessionView; explanation: string; rating: RatingView | null };

const check = new RatingCheck();

function RatingScreen() {
	const { session, explanation, rating } = useLoaderData() as Loaded;
	const { cases } = useRouteLoaderData('frame') as SurveyData;
	const last = VisitOrder.after(cases, session.row_id) === undefined;
	const { token = '' } = useParams();
	const busy = useNavigation().state !== 'idle';
	const [errors, setErrors] = useState<Record<string, string>>({});
	const t = DemoTexts.get;

	const row = (question: typeof RatingForm.questions[number]) => (
		<ScoreRow
			name={question}
			question={t(`question.${question}`)}
			hint={t(`question.${question}.hint`)}
			low={t(`question.${question}.low`)}
			high={t(`question.${question}.high`)}
			chosen={rating?.scores[question]}
			error={errors[question]}
		/>
	);

	return (
		<div className="grid gap-5 lg:grid-cols-2 lg:items-start">
			{/* beside the rating on a wide window: the patient and the journey it rates */}
			<div className={aside}>
				<Presentation sections={session.visible} />
				{session.steps.map(step => <StepCard key={step.index} step={step} target={session.target_names[0] ?? ''} />)}
			</div>

			<Form
				method="post"
				className={`${column} lg:max-w-none`}
				onChange={e => {
					// a question's message leaves once it has its score
					const field = e.nativeEvent.target;
					if (field instanceof HTMLInputElement && field.name in errors) setErrors(Object.fromEntries(Object.entries(errors).filter(([question]) => question !== field.name)));
				}}
				onSubmit={e => {
					const found = check.check(e.currentTarget);
					setErrors(found);
					const first = Object.keys(found)[0];
					if (first) {
						e.preventDefault();
						document.getElementById(`${first}-question`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
					}
				}}
			>
				<input type="hidden" name="row_id" value={session.row_id} />
				<TopLine to={DemoPaths.journey(token, session.session_id)} back={t('rating.back')} rowId={session.row_id} />
				<Heading title={t('rating.decisions')} intro={t('rating.decisionsIntro')} />
				{row('decisions')}

				<hr className="m-0 w-full border-0 border-t border-line" />

				<Heading later title={t('rating.explanation')} intro={t('rating.explanationIntro')} />
				<section className={`${box} flex flex-col gap-3`}>
					{TemperatureFormat.celsius(explanation).split(/\n{2,}/).map((paragraph, i) => <p key={i} className="m-0 text-[15px] leading-relaxed">{paragraph}</p>)}
				</section>
				{row('faithful')}
				{row('clinical')}

				<div className={card}>
					<label htmlFor="review" className={smallLabel}>{t('rating.review')}</label>
					<textarea id="review" name="review" rows={4} maxLength={4000} defaultValue={rating?.review ?? ''} className="w-full resize-y rounded-lg border border-muted bg-white px-3 py-2 text-[15px] text-ink focus:outline-2 focus:outline-primary" />
				</div>

				<button type="submit" disabled={busy} className={mainButton}>{t(busy ? 'rating.sending' : last ? 'rating.submitLast' : 'rating.submit')}</button>
				<p className="m-0 text-[13px] leading-normal text-soft">{t('rating.note')}</p>
			</Form>
		</div>
	);
}

export const ratingRoute: RouteObject = {
	path: 'session/:sessionId/rate',
	element: <RatingScreen />,
	// the ended session, its explanation, and the rating the doctor stored for the case, when there is one; a running session goes back
	// to its journey, and an address that names none goes home
	loader: async ({ params }) => {
		const token = params.token ?? '';
		const session = await DemoApi.session(token, params.sessionId ?? '');
		if (session === null) return redirect(DemoPaths.home(token));
		if (session.alive) return redirect(DemoPaths.journey(token, session.session_id));
		const [explanation, rating] = await Promise.all([DemoApi.explain(token, session.session_id), DemoApi.rating(token, session.row_id)]);
		return { session, explanation, rating } satisfies Loaded;
	},
	// the rating sent, then the visit after this one, which is open by now; home after the last
	action: async ({ request, params }) => {
		const token = params.token ?? '';
		const form = await request.formData();
		const rowId = RatingForm.rowId(form);
		await DemoApi.submit(token, rowId, RatingForm.body(form));
		const next = VisitOrder.after(await DemoApi.cases(token), rowId);
		return redirect(next ? DemoPaths.patient(token, next.row_id) : DemoPaths.home(token));
	}
};
