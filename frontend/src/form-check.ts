/* A form's check before it is sent, one class per form: a message for each field that isn't right; none means the form may go. */
export interface FormCheck {
	check(form: HTMLFormElement): Record<string, string>;
}
