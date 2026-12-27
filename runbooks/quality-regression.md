# Runbook: answers got worse

**Trigger:** judge score drop, thumbs-down spike, or a complaint about unsafe output.

1. Unsafe or leaking data? Turn the feature off first, investigate second.
2. Group bad traces by `app.release_hash`. One hash means a release problem: roll back.
3. All hashes? Check for a provider model change, then the live vector index and its build date.
4. Only one topic? Look at drift: users may be asking something new.
5. Save ten bad traces as eval cases BEFORE fixing anything.

**Recovered when:** the new cases pass and the sampled score is back to baseline.
