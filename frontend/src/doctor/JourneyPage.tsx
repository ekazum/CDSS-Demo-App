/* The journey of a patient, one step at a time: each test, its result and the predicted risk after it. */
import { useEffect, useRef } from 'react';
import { Form, Link, redirect, useLoaderData, useNavigation, useParams, type RouteObject } from 'react-router';
import { DemoPaths } from '../demo-paths';
import { DemoTexts } from '../demo-texts';
import { Heading, mainButton, plainButton } from '../parts';
import { DemoApi, type SessionView } from './demo-api';
import { aside, column, Presentation, RiskValue, StepCard, TopLine } from './doctor-parts';
import { RiskFormat } from './risk-format';

function JourneyScreen() {
	const session = useLoaderData() as SessionView;
	const { token = '' } = useParams();
	const busy = useNavigation().state !== 'idle';
	const t = DemoTexts.get;
	const count = session.steps.length;
	const target = session.target_names[0] ?? '';
	const onArrival = RiskFormat.percent(session.baseline_probs);

	// a new step comes into view, with the buttons under it
	const buttons = useRef<HTMLDivElement>(null);
	useEffect(() => { if (count > 0) buttons.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }, [count]);

	return (
		<div className="grid gap-5 lg:grid-cols-2 lg:items-start">
			{/* beside the journey on a wide window: what was known on arrival */}
			<div className={aside}>
				<Presentation sections={session.visible} />
			</div>

			<div className={`${column} lg:max-w-none`}>
				<TopLine to={DemoPaths.patient(token, session.row_id)} back={t('journey.back')} rowId={session.row_id} />
				<Heading title={t('journey.title')} intro={t('journey.intro')} />
				<RiskValue
					target={target}
					probs={session.probs}
					note={count === 0 ? DemoTexts.fill('journey.onArrival', { risk: onArrival }) : DemoTexts.fill('journey.steps', { risk: onArrival, step: count })}
				/>
				{session.steps.map(step => <StepCard key={step.index} step={step} target={target} />)}

				<div ref={buttons} className="scroll-mb-5">
					{session.alive ? (
						<Form method="post" replace preventScrollReset className="grid grid-cols-2 gap-2.5">
							<button type="submit" name="intent" value="next" disabled={busy} className={mainButton}>{t('journey.next')}</button>
							<button type="submit" name="intent" value="all" disabled={busy} className={plainButton}>{t('journey.all')}</button>
						</Form>
					) : (
						<div className="flex flex-col gap-2.5">
							<Link to={DemoPaths.rating(token, session.session_id)} className={mainButton}>{t('journey.rate')}</Link>
							<Link to={DemoPaths.patient(token, session.row_id)} className="inline-flex min-h-11 items-center justify-center text-[15px] font-medium text-primary-dark">{t('journey.replay')}</Link>
						</div>
					)}
				</div>
			</div>
		</div>
	);
}

export const journeyRoute: RouteObject = {
	path: 'session/:sessionId',
	element: <JourneyScreen />,
	// the session, or home when the address names none
	loader: async ({ params }) => await DemoApi.session(params.token ?? '', params.sessionId ?? '') ?? redirect(DemoPaths.home(params.token ?? '')),
	// one more step, or every step to the end; the address then names the new session
	action: async ({ request, params }) => {
		const token = params.token ?? '';
		const all = (await request.formData()).get('intent') === 'all';
		let session = await DemoApi.step(token, params.sessionId ?? '');
		while (all && session.alive) session = await DemoApi.step(token, session.session_id);
		return redirect(DemoPaths.journey(token, session.session_id));
	}
};
