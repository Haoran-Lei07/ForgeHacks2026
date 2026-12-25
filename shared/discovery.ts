export type LocalSignal = {
  domain: string;
  activeDays: number;
  lastSeenDaysAgo: number;
  loginDays: number;
  accountSettingsDays: number;
  personalAreaDays: number;
};
export type Suggestion = {
  domain: string;
  score: number;
  reasonCodes: string[];
  tier: "recommended" | "review";
  mode: "rules";
};
type Tag = "login" | "settings" | "personal" | "active";
export type PathRules = Record<
  string,
  Partial<Record<Exclude<Tag, "active">, RegExp>>
>;
export const paths: PathRules = {
  "notes.example": {
    settings: /^\/settings(\/|$)/,
    personal: /^\/workspace(\/|$)/,
    login: /^\/login\/?$/,
  },
  "github.com": {
    settings: /^\/settings\/(profile|account)\/?$/,
    personal: /^\/notifications\/?$/,
    login: /^\/login\/?$/,
  },
};

export function rankSignal(s: LocalSignal) {
    let score = 0;
    const reasonCodes: string[] = [];
    function add(code: string, value: number) {
      score += value;
      reasonCodes.push(code);
    }
    if (s.accountSettingsDays >= 1) add("settings", 40);
    if (s.personalAreaDays >= 2) add("personal", 25);
    if (s.loginDays >= 2) add("login", 10);
    if (s.activeDays >= 3) add("active", 15);
    if (s.lastSeenDaysAgo <= 30) add("recent", 10);
    return {score, reasonCodes, tier: score>=60 && (s.accountSettingsDays>=1 || s.personalAreaDays>=2)
      ? "recommended" as const : "review" as const}
}
