/* The welcome to the survey, in Hebrew: what the system does, what the doctor is asked to do, where the data comes from, and what is good to know. */
import { useEffect, type ReactNode } from 'react';
import { Link, useParams, useRouteLoaderData, type RouteObject } from 'react-router';
import { DemoPaths } from '../demo-paths';
import { DemoTexts } from '../demo-texts';
import { card, Heading, mainButton } from '../parts';
import { badge, column } from './doctor-parts';
import type { SurveyData } from './visit-order';
import { WelcomeSeen } from './welcome-seen';

const steps = ['welcome.step1', 'welcome.step2', 'welcome.step3'] as const;

// one card of the welcome: its heading, with its text under it
function WelcomeCard({ title, children }: { title: string; children: ReactNode }) {
	return (
		<section className={card}>
			<h2 className="m-0 text-base font-semibold">{title}</h2>
			{children}
		</section>
	);
}

function WelcomeScreen() {
	const { survey } = useRouteLoaderData('frame') as SurveyData;
	const { token = '' } = useParams();
	const t = DemoTexts.get;
	const start = survey.next_row_id === null ? DemoPaths.home(token) : DemoPaths.patient(token, survey.next_row_id);

	// from now on the link opens home
	useEffect(() => WelcomeSeen.mark(token), [token]);

	return (
		<div dir="rtl" lang="he" className={column}>
			<Heading title={t('welcome.title')} intro={t('welcome.intro')} />

			<WelcomeCard title={t('welcome.systemTitle')}>
				<p className="m-0 text-[15px] leading-normal">{t('welcome.systemText')}</p>
			</WelcomeCard>

			<WelcomeCard title={t('welcome.askTitle')}>
				<p className="m-0 text-[15px] leading-normal">{DemoTexts.fill('welcome.askLead', { total: survey.total })}</p>
				<ol className="m-0 flex list-none flex-col gap-2.5 p-0">
					{steps.map((step, i) => (
						<li key={step} className="flex gap-2.5">
							<div className={badge}>{i + 1}</div>
							<div className="min-w-0 flex-1 pt-0.5 text-[15px] leading-normal">{t(step)}</div>
						</li>
					))}
				</ol>
			</WelcomeCard>

			<WelcomeCard title={t('welcome.dataTitle')}>
				<p className="m-0 text-[15px] leading-normal">{t('welcome.dataText')}</p>
			</WelcomeCard>

			<WelcomeCard title={t('welcome.knowTitle')}>
				<p className="m-0 text-[15px] leading-normal">{t('welcome.knowText')}</p>
			</WelcomeCard>

			<Link to={start} className={mainButton}>{t('welcome.start')}</Link>
		</div>
	);
}

// (what it shows, the frame's loader has read)
export const welcomeRoute: RouteObject = {
	path: 'welcome',
	element: <WelcomeScreen />
};
