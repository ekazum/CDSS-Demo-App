/* The calls to the backend's admin API (/api/admin/...), each with the admin secret of AdminSession. Its types are the generated schema's. */
import { ApiCall } from '../api-call';
import type { components } from '../api/schema';
import { AdminSession } from './admin-session';

export type DoctorView = components['schemas']['DoctorView'];
export type DoctorsView = components['schemas']['DoctorsView'];
export type DoctorLinkView = components['schemas']['DoctorLinkView'];
export type RunView = components['schemas']['RunView'];
export type AdminCaseView = components['schemas']['AdminCaseView'];
export type AdminSurveyView = components['schemas']['AdminSurveyView'];
export type AdminRatingsView = components['schemas']['AdminRatingsView'];
export type RatedCaseView = components['schemas']['RatedCaseView'];
export type DoctorRatingView = components['schemas']['DoctorRatingView'];

export class AdminApi {
	// the name the ratings download is saved under
	static readonly ratingsFile = 'ratings.csv';

	// the doctors with their progress and link state; null when the server refuses the secret
	static async doctors(): Promise<DoctorsView | null> {
		return AdminApi.read<DoctorsView>('/admin/doctors');
	}

	// a new doctor with a personal link; the answer carries the link's token, this once
	static async addDoctor(name: string): Promise<DoctorLinkView> {
		return ApiCall.send<DoctorLinkView>(AdminApi.secret(), 'POST', '/admin/doctors', { name });
	}

	// a new link for a doctor, which ends the earlier one
	static async newLink(doctorId: number): Promise<DoctorLinkView> {
		return ApiCall.send<DoctorLinkView>(AdminApi.secret(), 'POST', `/admin/doctors/${doctorId}/link`);
	}

	// a doctor's link ended; the doctor and the ratings stay
	static async revoke(doctorId: number): Promise<void> {
		return ApiCall.done(AdminApi.secret(), 'DELETE', `/admin/doctors/${doctorId}/link`);
	}

	// the run on the server and every visit with its place in the survey; null when the server refuses the secret
	static async survey(): Promise<AdminSurveyView | null> {
		return AdminApi.read<AdminSurveyView>('/admin/survey');
	}

	// these visits made the survey, in this order
	static async saveSurvey(rowIds: number[]): Promise<AdminSurveyView> {
		return ApiCall.send<AdminSurveyView>(AdminApi.secret(), 'PUT', '/admin/survey', { row_ids: rowIds });
	}

	// every visit with the judge's scores and each doctor's rating; null when the server refuses the secret
	static async ratings(): Promise<AdminRatingsView | null> {
		return AdminApi.read<AdminRatingsView>('/admin/ratings');
	}

	// the ratings as a CSV file, one row per rating
	static async ratingsCsv(): Promise<Blob> {
		return ApiCall.file(AdminApi.secret(), `/admin/${AdminApi.ratingsFile}`);
	}

	// what a screen shows, or null when nobody is signed in or the server refuses the secret (401); a refused secret also ends the
	// session
	private static async read<T>(path: string): Promise<T | null> {
		if (AdminSession.secret() === null) return null;
		const answer = await ApiCall.ask<T>(AdminApi.secret(), 'GET', path, [401]);
		if (answer === null) AdminSession.close();
		return answer;
	}

	private static secret(): string {
		return AdminSession.secret() ?? '';
	}
}
