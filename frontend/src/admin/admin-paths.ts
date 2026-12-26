/* The addresses of the admin screens, and the personal link the admin hands to a doctor. */
import { DemoPaths } from '../demo-paths';

export class AdminPaths {
	static signIn(): string {
		return '/admin/sign-in';
	}

	static doctors(): string {
		return '/admin';
	}

	static survey(): string {
		return '/admin/survey';
	}

	static ratings(): string {
		return '/admin/ratings';
	}

	static access(): string {
		return '/admin/access';
	}

	// the whole address of the cdss-survey MCP on this server, as Claude is given it
	static mcpAddress(): string {
		return `${window.location.origin}/mcp`;
	}

	// a doctor's personal link, whole, as it is sent to the doctor
	static doctorLink(token: string): string {
		return window.location.origin + DemoPaths.home(token);
	}
}
