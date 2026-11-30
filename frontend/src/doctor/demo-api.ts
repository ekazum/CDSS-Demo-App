/* The calls to the backend's JSON API (/api/...), each with the doctor's link token. Its types are the generated schema's. */
import { ApiCall } from '../api-call';
import type { components } from '../api/schema';

export type SurveyView = components['schemas']['SurveyView'];
export type CaseView = components['schemas']['CaseView'];
export type SessionView = components['schemas']['SessionView'];
export type SectionView = components['schemas']['SectionView'];
export type StepView = components['schemas']['StepView'];
export type RatingBody = components['schemas']['RatingBody'];
export type RatingView = components['schemas']['RatingView'];
type ExplainView = components['schemas']['ExplainView'];

export class DemoApi {
	// the doctor's name, the targets served, the progress and the next case
	static async survey(token: string): Promise<SurveyView> {
		return ApiCall.send<SurveyView>(token, 'GET', '/survey');
	}

	// the survey's visits in the order every doctor follows
	static async cases(token: string): Promise<CaseView[]> {
		return ApiCall.send<CaseView[]>(token, 'GET', '/cases');
	}

	// a new session on a case: the presentation, no step revealed; null for a case outside the survey or not open yet
	static async start(token: string, rowId: number): Promise<SessionView | null> {
		return DemoApi.ask<SessionView>(token, 'POST', '/sessions', { row_id: rowId });
	}

	// a session as it stands, or null when the id names none or its visit is not open yet
	static async session(token: string, sessionId: string): Promise<SessionView | null> {
		return DemoApi.ask<SessionView>(token, 'GET', `/sessions/${encodeURIComponent(sessionId)}`);
	}

	// the session with one more step revealed, under its new id
	static async step(token: string, sessionId: string): Promise<SessionView> {
		return ApiCall.send<SessionView>(token, 'POST', `/sessions/${encodeURIComponent(sessionId)}/step`);
	}

	// the explanation of an ended episode
	static async explain(token: string, sessionId: string): Promise<string> {
		return (await ApiCall.send<ExplainView>(token, 'POST', `/sessions/${encodeURIComponent(sessionId)}/explain`)).text;
	}

	// the doctor's stored rating of a case, or null when there is none
	static async rating(token: string, rowId: number): Promise<RatingView | null> {
		return DemoApi.ask<RatingView>(token, 'GET', `/cases/${rowId}/rating`);
	}

	// a rating sent; the server's answer is the rating as stored
	static async submit(token: string, rowId: number, body: RatingBody): Promise<RatingView> {
		return ApiCall.send<RatingView>(token, 'PUT', `/cases/${rowId}/rating`, body);
	}

	// what the server answers, or null when it has no such item (404) or the item is not open to the doctor yet (409)
	private static async ask<T>(token: string, method: string, path: string, body?: object): Promise<T | null> {
		return ApiCall.ask<T>(token, method, path, [404, 409], body);
	}
}
