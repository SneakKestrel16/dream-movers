/** Tries a download again when it fails: web hosts turn the odd request away when busy. */
export async function again<T>(job: () => Promise<T>, tries = 5): Promise<T> {
  for (let i = 1; ; i++)
    try {
      return await job();
    } catch (error) {
      if (i >= tries) throw error;
      // Spread out, so two hundred files do not all come back at the same moment.
      await new Promise((r) => setTimeout(r, 300 * 2 ** (i - 1) * (0.5 + Math.random())));
    }
}

/** Fetches a file, treating "not now" as a failure instead of as its contents. */
export const get = (url: string): Promise<Response> =>
  again(async () => {
    const answer = await fetch(url);
    if (!answer.ok) throw new Error(`${url}: ${answer.status}`);
    return answer;
  });
