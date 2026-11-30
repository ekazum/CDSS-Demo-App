/* The rating form's check before it is sent: every question has its score. */
import { DemoTexts } from '../demo-texts';
import type { FormCheck } from '../form-check';
import { RatingForm } from './rating-form';

export class RatingCheck implements FormCheck {
	check(form: HTMLFormElement): Record<string, string> {
		const data = new FormData(form);
		const errors: Record<string, string> = {};
		for (const question of RatingForm.questions) if (!data.has(question)) errors[question] = DemoTexts.get('rating.noScore');
		return errors;
	}
}
