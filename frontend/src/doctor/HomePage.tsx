/* The doctor's home: the progress through the survey, the way on, and the visits by number. */
import { Link, Navigate, useParams, useRouteLoaderData, type RouteObject } from 'react-router';
import { DemoPaths } from '../demo-paths';
import { DemoTexts } from '../demo-texts';
import { box, card, mainButton } from '../parts';
import { column } from './doctor-parts';
import { VisitOrder, type SurveyData } from './visit-order';
import { WelcomeSeen } from './welcome-seen';

const cell = 'flex h-11 items-center justify-center rounded-lg text-[15px] font-semibold';

// the survey's visits by number: a rated one and the next one lead to their visit, a later one waits its turn
function VisitPages() {
	const { survey, cases } = useRouteLoaderData('frame') as SurveyData;
	const { token = '' } = useParams();
	return (
		<ol className="m-0 grid list-none grid-cols-[repeat(auto-fill,minmax(2.75rem,1fr))] gap-2 p-0">
			{cases.map(item => {
				const state = item.rated ? 'rated' : VisitOrder.open(survey, item) ? 'next' : 'locked';
				const label = DemoTexts.fill(`home.visit.${state}`, { position: item.position });
				return (
					<li key={item.row_id}>
						{state === 'locked'
							? <span role="link" aria-label={label} aria-disabled="true" className={`${cell} border border-line bg-page text-muted`}>{item.position}</span>
							: (
								<Link
									to={DemoPaths.patient(token, item.row_id)}
									aria-label={label}
									className={`${cell} ${state === 'rated' ? 'bg-tint text-primary-dark hover:bg-primary hover:text-white' : 'border-2 border-primary bg-white text-primary-dark'}`}
								>
									{item.position}
								</Link>
							)}
					</li>
				);
			})}
		</ol>
	);
}

function HomeScreen() {
	const { survey } = useRouteLoaderData('frame') as SurveyData;
	const { token = '' } = useParams();
	const t = DemoTexts.get;

	// a new doctor meets the welcome first, once
	if (survey.rated === 0 && !WelcomeSeen.has(token)) return <Navigate replace to={DemoPaths.welcome(token)} />;

	const rated = DemoTexts.fill('home.rated', { rated: survey.rated, total: survey.total });
	const share = survey.total === 0 ? 0 : Math.round(survey.rated * 100 / survey.total);
	return (
		<div className={column}>
			<div className="flex flex-col gap-1.5">
				<label htmlFor="target" className="text-[13px] font-medium text-soft">{t('home.target')}</label>
				<select id="target" defaultValue={survey.targets[0]?.id} className="h-11 rounded-lg border border-muted bg-white px-2.5 text-[15px] text-ink focus:outline-2 focus:outline-primary">
					{survey.targets.map(target => <option key={target.id} value={target.id}>{target.name}</option>)}
				</select>
			</div>

			<section className={card}>
				<div className="flex items-baseline justify-between gap-3">
					<h2 className="m-0 text-base font-semibold">{t('home.progress')}</h2>
					<div className="text-sm text-soft">{rated}</div>
				</div>
				<div role="img" aria-label={rated} className="h-2 rounded-full bg-tint">
					<div className="h-2 rounded-full bg-primary" style={{ width: `${share}%` }} />
				</div>
			</section>

			{survey.next_row_id === null
				? <div className={`${box} text-[15px]`}>{t('home.allRated')}</div>
				: <Link to={DemoPaths.patient(token, survey.next_row_id)} className={mainButton}>{t(survey.rated === 0 ? 'home.start' : 'home.continue')}</Link>}

			<section className={card}>
				<h2 className="m-0 text-base font-semibold">{t('home.visits')}</h2>
				<VisitPages />
				<div className="text-[13px] leading-normal text-soft">{t('home.visitsHint')}</div>
			</section>

			<p className="m-0 text-[13px] leading-normal text-soft">{t('home.note')}</p>

			<Link to={DemoPaths.welcome(token)} className="inline-flex min-h-11 items-center self-start text-[13px] font-medium text-primary hover:text-primary-dark">{t('welcome.homeLink')}</Link>
		</div>
	);
}

// (what it shows, the frame's loader has read)
export const homeRoute: RouteObject = {
	index: true,
	element: <HomeScreen />
};
