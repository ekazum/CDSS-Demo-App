/* The rating as the form gives it: its questions in the order the form asks them, and the body the server takes. */
import type { RatingBody } from './demo-api';

export class RatingForm {
	// the questions, the test decisions first and then the three about the explanation
	static readonly questions = ['decisions', 'faithful', 'clinical', 'complete'] as const;

	// the case the form rates
	static rowId(form: FormData): number {
		return Number(form.get('row_id'));
	}

	// one score per question, and the review when one was written
	static body(form: FormData): RatingBody {
		const review = String(form.get('review') ?? '').trim();
		return {
			scores: Object.fromEntries(RatingForm.questions.map(question => [question, Number(form.get(question))])),
			review: review === '' ? null : review
		};
	}
}
