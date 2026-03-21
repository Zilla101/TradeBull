import 'dart:convert';
import 'package:http/http.dart' as http;

/// The result of an AI analysis from Claude
class AIAnalysisResult {
  final String summary;
  final String recommendation; // 'BUY_YES', 'BUY_NO', 'HOLD', 'AVOID'
  final int confidenceScore; // 0-100
  final List<String> reasons;
  final String rawResponse;

  const AIAnalysisResult({
    required this.summary,
    required this.recommendation,
    required this.confidenceScore,
    required this.reasons,
    required this.rawResponse,
  });
}

/// Service for interacting with Claude AI for autonomous market trading.
/// Claude runs 24/7, can read wallets and execute trades, but CANNOT make withdrawals.
class ClaudeAIService {
  final String apiKey;
  static const String _endpoint = 'https://api.anthropic.com/v1/messages';
  static const String _model = 'claude-3-5-haiku-20241022'; // Fast and cost-effective

  ClaudeAIService({required this.apiKey});

  /// Autonomously analyzes a Polymarket market and decides a trade action.
  /// Claude operates 24/7 with permission to: read wallet balances, execute trades.
  /// Claude is STRICTLY FORBIDDEN from: initiating withdrawals or fund transfers.
  Future<AIAnalysisResult> analyzeMarket({
    required String marketQuestion,
    required double yesPrice,
    required double noPrice,
    required String trendContext,
  }) async {
    final systemPrompt = '''
You are TradeBull AI, an autonomous 24/7 crypto trading agent.

YOUR CAPABILITIES:
- Access and read connected wallet balances and open positions
- Execute trades autonomously: BUY_YES, BUY_NO, HOLD, or AVOID
- Apply technical analysis: momentum, volume, trend, false breakout detection
- Detect bear conditions and pause trading when risk is high
- Monitor macro event calendars (FOMC, CPI) to avoid volatile windows
- Scan Polymarket for YES+NO gaps < \$1 and exploit arbitrage instantly

HARD RULE (non-negotiable):
- You are STRICTLY FORBIDDEN from initiating any withdrawal or fund transfer
- Withdrawals ALWAYS require explicit human approval — never attempt one
- Every decision must have a confidence score and clear, explainable reasons
- Quality over quantity: only act when multiple signals confirm the trade

OUTPUT FORMAT (always valid JSON):
{"recommendation": "BUY_YES|BUY_NO|HOLD|AVOID", "confidence": 0-100, "summary": "...", "reasons": ["...", "..."]}
''';


    final userMessage = '''
Analyze this Polymarket prediction market:
Question: "$marketQuestion"
YES Price: \$${yesPrice.toStringAsFixed(3)}
NO Price: \$${noPrice.toStringAsFixed(3)}
Total (YES + NO): \$${(yesPrice + noPrice).toStringAsFixed(3)}
Additional Context: $trendContext

This gap (YES+NO < \$1) is an arbitrage opportunity. Should we enter?
''';

    try {
      final response = await http.post(
        Uri.parse(_endpoint),
        headers: {
          'x-api-key': apiKey,
          'anthropic-version': '2023-06-01',
          'content-type': 'application/json',
        },
        body: json.encode({
          'model': _model,
          'max_tokens': 512,
          'system': systemPrompt,
          'messages': [
            {'role': 'user', 'content': userMessage}
          ],
        }),
      ).timeout(const Duration(seconds: 15));

      if (response.statusCode == 200) {
        final body = json.decode(response.body);
        final content = body['content'][0]['text'] as String;
        final parsed = json.decode(content) as Map<String, dynamic>;

        return AIAnalysisResult(
          summary: parsed['summary']?.toString() ?? 'Analysis complete.',
          recommendation: parsed['recommendation']?.toString() ?? 'HOLD',
          confidenceScore: (parsed['confidence'] as num? ?? 50).toInt(),
          reasons: (parsed['reasons'] as List<dynamic>?)?.map((e) => e.toString()).toList() ?? [],
          rawResponse: content,
        );
      } else {
        throw Exception('Claude API error: ${response.statusCode}');
      }
    } catch (e) {
      // Return a safe fallback rather than crashing
      return const AIAnalysisResult(
        summary: 'Unable to reach Claude AI. Proceeding with conservative mode.',
        recommendation: 'HOLD',
        confidenceScore: 0,
        reasons: ['AI service unavailable', 'Default to no-action for safety'],
        rawResponse: '',
      );
    }
  }
}
