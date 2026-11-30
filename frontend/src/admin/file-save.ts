/* A file the server answered, saved through the browser's download. */
export class FileSave {
	static save(file: Blob, name: string): void {
		const address = URL.createObjectURL(file);
		const link = document.createElement('a');
		link.href = address;
		link.download = name;
		link.click();
		URL.revokeObjectURL(address);
	}
}
