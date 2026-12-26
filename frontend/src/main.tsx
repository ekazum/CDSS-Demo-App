/* The application's start-up and the addresses of its screens: the doctor's under a personal link, the admin's under /admin. */
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { createBrowserRouter, redirect, RouterProvider } from 'react-router';
import { AdminPaths } from './admin/admin-paths';
import { AdminSession } from './admin/admin-session';
import { adminAccessRoute } from './admin/AdminAccessPage';
import { adminDoctorsRoute } from './admin/AdminDoctorsPage';
import { AdminFrame } from './admin/AdminFrame';
import { adminRatingsRoute } from './admin/AdminRatingsPage';
import { adminSignInRoute } from './admin/AdminSignInPage';
import { adminSurveyRoute } from './admin/AdminSurveyPage';
import { DemoTexts } from './demo-texts';
import { DemoApi } from './doctor/demo-api';
import { Frame } from './doctor/Frame';
import { homeRoute } from './doctor/HomePage';
import { journeyRoute } from './doctor/JourneyPage';
import { patientRoute } from './doctor/PatientPage';
import { ratingRoute } from './doctor/RatingPage';
import type { SurveyData } from './doctor/visit-order';
import { welcomeRoute } from './doctor/WelcomePage';
import './styles.css';

const router = createBrowserRouter([
	{
		id: 'frame',
		path: '/d/:token',
		element: <Frame />,
		hydrateFallbackElement: <></>,
		errorElement: <p className="p-6">{DemoTexts.get('frame.error')}</p>,
		// the doctor's survey state and the survey's visits, which every screen under the frame reads
		loader: async ({ params }): Promise<SurveyData> => {
			const token = params.token ?? '';
			const [survey, cases] = await Promise.all([DemoApi.survey(token), DemoApi.cases(token)]);
			return { survey, cases };
		},
		children: [homeRoute, welcomeRoute, patientRoute, journeyRoute, ratingRoute]
	},
	{
		path: '/admin',
		hydrateFallbackElement: <></>,
		errorElement: <p className="p-6">{DemoTexts.get('frame.error')}</p>,
		children: [
			adminSignInRoute,
			{
				id: 'admin',
				element: <AdminFrame />,
				// the admin screens are for a signed-in admin; anyone else goes to the sign-in
				loader: () => AdminSession.secret() === null ? redirect(AdminPaths.signIn()) : null,
				children: [adminDoctorsRoute, adminSurveyRoute, adminRatingsRoute, adminAccessRoute]
			}
		]
	}
]);

createRoot(document.getElementById('root')!).render(
	<StrictMode>
		<RouterProvider router={router} />
	</StrictMode>
);
