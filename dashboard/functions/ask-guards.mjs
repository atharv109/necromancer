export const unknown = "I don't know that one — the full record is on GitHub: https://github.com/atharv109/necromancer"

export function numbers(text) {
  return Array.from(text.matchAll(/[0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?/g), ([value]) => value.replaceAll(',', ''))
}

export function containsBannedWords(answer) {
  if (/proven|proof that|behavior-verified|guarantee|every one passes|all tests pass/i.test(answer)) return true
  return /untouched/i.test(answer) && !/\bezodf(?:['’]s)?\s+(?:original\s+)?tests\b[^.!?]*\buntouched\b/i.test(answer)
}

export function hasUnexpectedNumber(answer, allowed) {
  return numbers(answer).some((value) =>
    !allowed.has(value) && !/^3\.\d{1,2}$/.test(value) && !/^(?:19|20)\d{2}$/.test(value))
}
