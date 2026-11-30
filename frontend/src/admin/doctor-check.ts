/* The add-a-doctor form's check before it is sent: the doctor has a name. */
import { DemoTexts } from '../demo-texts';
import type { FormCheck } from '../form-check';

export class DoctorCheck implements FormCheck {
	check(form: HTMLFormElement): Record<string, string> {
		const name = String(new FormData(form).get('name') ?? '').trim();
		return name === '' ? { name: DemoTexts.get('admin.doctors.noName') } : {};
	}
}
