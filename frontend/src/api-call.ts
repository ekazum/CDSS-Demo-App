/* One call to the backend's JSON API (/api/...) with a bearer value, and its answer read. */
export class ApiCall {
	// the JSON answer, or null when the server answers with one of the statuses its caller names
	static async ask<T>(bearer: string, method: string, path: string, quiet: readonly number[], body?: object): Promise<T | null> {
		const answer = await ApiCall.answer(bearer, method, path, quiet, body);
		return answer === null ? null : await answer.json() as T;
	}

	// the JSON answer of a call the screen needs; an error answer throws, and the route's error element shows
	static async send<T>(bearer: string, method: string, path: string, body?: object): Promise<T> {
		return await (await ApiCall.sure(bearer, method, path, body)).json() as T;
	}

	// a call the server answers with nothing (204)
	static async done(bearer: string, method: string, path: string, body?: object): Promise<void> {
		await (await ApiCall.sure(bearer, method, path, body)).text();
	}

	// the file a download answers
	static async file(bearer: string, path: string): Promise<Blob> {
		return (await ApiCall.sure(bearer, 'GET', path)).blob();
	}

	// a file sent as the body of a PUT: its JSON answer, or the error status with the server's reasons (a 422 lists several)
	static async sendFile<T>(bearer: string, path: string, file: Blob): Promise<{ value: T } | { status: number; reasons: string[] }> {
		const answer = await fetch('/api' + path, {
			method: 'PUT',
			headers: { Authorization: `Bearer ${bearer}`, 'Content-Type': 'application/octet-stream' },
			body: file
		});
		if (answer.ok) return { value: await answer.json() as T };
		const detail: unknown = await answer.json().then(body => (body as { detail?: unknown }).detail, () => undefined);
		const reasons = Array.isArray(detail) ? detail.map(String) : typeof detail === 'string' ? [detail] : [];
		return { status: answer.status, reasons };
	}

	// the answer of a call that names no quiet status
	private static async sure(bearer: string, method: string, path: string, body?: object): Promise<Response> {
		const answer = await ApiCall.answer(bearer, method, path, [], body);
		if (answer === null) throw new Error(`${path}: no answer`);
		return answer;
	}

	// one call, with the bearer value, and the body's type when it has one: the answer, or null for a quiet status; any other error
	// answer throws
	private static async answer(bearer: string, method: string, path: string, quiet: readonly number[], body?: object): Promise<Response | null> {
		const headers: Record<string, string> = { Authorization: `Bearer ${bearer}` };
		if (body !== undefined) headers['Content-Type'] = 'application/json';
		const answer = await fetch('/api' + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
		// (a quiet answer's body read too, so that the request ends)
		if (quiet.includes(answer.status)) { await answer.text().catch(() => ''); return null; }
		if (!answer.ok) throw new Error(`${path}: HTTP ${answer.status}`);
		return answer;
	}
}
