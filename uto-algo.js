(function() {
  "use strict";

  // 1. Levenshtein Distance for Typo-Tolerant Fuzzy Matching
  function editDist(a, b) {
    if (Math.abs(a.length - b.length) > 2) return 99;
    const dp = Array.from({ length: a.length + 1 }, (_, i) => [i]);
    for (let j = 0; j <= b.length; j++) dp[0][j] = j;
    for (let i = 1; i <= a.length; i++) {
      for (let j = 1; j <= b.length; j++) {
        dp[i][j] = a[i - 1] === b[j - 1]
          ? dp[i - 1][j - 1]
          : 1 + Math.min(dp[i - 1][j], dp[i][j - 1], dp[i - 1][j - 1]);
      }
    }
    return dp[a.length][b.length];
  }

  // 2. Inverted Index & BM25 + Time-Decay Ranker
  class UTOAlgoEngine {
    constructor() {
      this.index = new Map();
      this.docs = [];
    }

    tokenize(str) {
      return (str || "").toLowerCase().replace(/[^a-z0-9+#.]+/g, " ").trim().split(/\s+/).filter(Boolean);
    }

    build(jobs) {
      this.index.clear();
      this.docs = jobs || [];
      this.docs.forEach((job, idx) => {
        const titleTokens = this.tokenize(job.title);
        const compTokens = this.tokenize(job.company);
        const locTokens = this.tokenize(job.location);
        const tagTokens = this.tokenize((job.tags || []).join(" "));

        const weights = new Map();
        titleTokens.forEach(t => weights.set(t, (weights.get(t) || 0) + 4.0));
        compTokens.forEach(t => weights.set(t, (weights.get(t) || 0) + 3.0));
        locTokens.forEach(t => weights.set(t, (weights.get(t) || 0) + 2.0));
        tagTokens.forEach(t => weights.set(t, (weights.get(t) || 0) + 1.5));

        weights.forEach((w, token) => {
          if (!this.index.has(token)) this.index.set(token, []);
          this.index.get(token).push({ idx, w });
        });
      });
    }

    search(query) {
      const qTokens = this.tokenize(query);
      if (!qTokens.length) return this.docs;

      const scores = new Float64Array(this.docs.length);
      const now = Date.now();

      qTokens.forEach(qt => {
        this.index.forEach((postings, term) => {
          let matchFactor = 0;
          if (term === qt) matchFactor = 1.0;
          else if (term.startsWith(qt) && qt.length >= 2) matchFactor = 0.75;
          else if (qt.length >= 4 && editDist(qt, term) === 1) matchFactor = 0.5;

          if (matchFactor > 0) {
            const idf = Math.log(1 + this.docs.length / (1 + postings.length));
            for (let i = 0; i < postings.length; i++) {
              const { idx, w } = postings[i];
              scores[idx] += w * idf * matchFactor;
            }
          }
        });
      });

      const ranked = [];
      for (let i = 0; i < this.docs.length; i++) {
        if (scores[i] > 0) {
          // Time-decay freshness boost (exponential boost for jobs < 6h old)
          const postedMs = Date.parse(this.docs[i].posted || "") || (now - 86400000);
          const ageHours = Math.max(0.1, (now - postedMs) / 3600000);
          const freshnessBoost = 1 + (1.5 / Math.sqrt(ageHours));
          const atsBoost = this.docs[i].direct_ats ? 1.25 : 1.0;
          ranked.push({ job: this.docs[i], score: scores[i] * freshnessBoost * atsBoost });
        }
      }

      ranked.sort((a, b) => b.score - a.score);
      return ranked.map(r => r.job);
    }
  }

  window.UTO_ALGO = new UTOAlgoEngine();

  // Hook into existing search input for instant algorithmic ranking
  window.addEventListener("DOMContentLoaded", () => {
    const qInput = document.getElementById("q");
    if (qInput) {
      qInput.placeholder = "Algorithmic search: role, company, stack, city (fuzzy + ranked)…";
    }
  });
})();
