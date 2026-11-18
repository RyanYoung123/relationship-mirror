import type { ToneType } from "./tone";

export const FAREWELLS: Record<ToneType, readonly string[]> = {
  social: [
    "把该说的话说清楚，剩下的交给时间。",
    "你不需要赢过谁，只需要把边界放回自己手里。",
    "职场里的功劳可以慢慢澄清，先把事实留好。",
    "下一次，先问清楚规则，再决定要不要投入。",
  ],
  romantic: [
    "先照顾好自己的感受，再决定要不要继续解释。",
    "一个人怎么回应你，也是一种答案。",
    "不用急着给关系下结论，先把自己放回中心。",
    "你可以想念，也可以不回头。",
  ],
  family: [
    "边界不是推开家人，而是让彼此知道怎么靠近。",
    "你可以爱他们，同时不认同他们的方式。",
    "把期待说具体，比反复失望更有用。",
    "先把自己照顾好，再谈理解和原谅。",
  ],
  general: [
    "你已经把事实和推测分开了，这就是往前走的一步。",
    "答案不一定马上出现，但你可以先做一个清楚的选择。",
    "把注意力放回今天能做的事上。",
    "你不需要一次想明白所有事。",
  ],
};

export const easterEggs: readonly string[] = [
  "情绪最强烈时，人更容易把推测当成事实。先给情绪起个名字，再决定说什么。",
  "沟通时可以试试「我观察到……我感到……我希望……」，把评价换成具体请求。",
  "如果心跳很快，先做 4 秒吸气、6 秒呼气，重复几轮，再进入对话。",
  "对方沉默不等于拒绝；先确认时间、场景和原话，再解释动机。",
];

/**
 * Pick a farewell from the tone pool plus the general pool.
 * `general` uses only its own pool; tests can inject a deterministic random.
 */
export function pickFarewell(
  tone: ToneType,
  random: () => number = Math.random,
): string {
  const pool =
    tone === "general"
      ? FAREWELLS.general
      : [...FAREWELLS[tone], ...FAREWELLS.general];
  const index = Math.min(
    pool.length - 1,
    Math.max(0, Math.floor(random() * pool.length)),
  );
  return pool[index];
}

export function pickEasterEgg(random: () => number = Math.random): string {
  const index = Math.min(
    easterEggs.length - 1,
    Math.max(0, Math.floor(random() * easterEggs.length)),
  );
  return easterEggs[index];
}
