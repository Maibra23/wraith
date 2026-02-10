export const TEST_CONFIG = {
  apiUrl: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000',
  analysisTimeout: 120000,
  pageLoadTimeout: 30000,
  scenarios: {
    salary:
      "I'm negotiating my salary. They offered $55,000, I currently make $50,000. I have another offer for $52,000.",
    simple: "Two players choose A or B. If both choose A, they get 3 each.",
  },
};
