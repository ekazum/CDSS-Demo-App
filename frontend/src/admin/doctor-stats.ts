/* The counts above the doctors table. */
import type { DoctorsView } from './admin-api';

export class DoctorStats {
	// the doctors whose link is valid
	static validLinks(view: DoctorsView): number {
		return view.doctors.filter(doctor => doctor.link_valid).length;
	}

	// the ratings stored, over all the doctors
	static ratings(view: DoctorsView): number {
		return view.doctors.reduce((sum, doctor) => sum + doctor.rated, 0);
	}

	// the ratings a complete survey holds: one per doctor and visit
	static possible(view: DoctorsView): number {
		return view.doctors.length * view.total;
	}
}
