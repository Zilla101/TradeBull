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

/// Service for interacting with Claude AI for market analysis.
/// Claude is given read-only market context and is sandboxed from financial execution.
class ClaudeAIService {
  final String apiKey;
  static const String _endpoint = 'https://api.anthropic.com/v1/messages';
  static const String _model = 'claude-3-5-haiku-20241022'; // Fast and cost-effective

  ClaudeAIService({required this.apiKey});

  /// Analyzes a Polymarket market question for trading signal.
  /// The prompt is sandboxed — Claude is not allowed to execute trades or withdrawals.
  Future<AIAnalysisResult> analyzeMarket({
    required String marketQuestion,
    required double yesPrice,
    required double noPrice,
    required String trendContext,
  }) async {
    final systemPrompt = '''
You are a trading signal analyst for TradeBull AI. Your role is strictly analytical:
- You can ONLY provide text-based analysis and recommendations.
- You have NO ability to execute trades, access wallets, or make withdrawals.
- You will analyze a prediction market and give your best signal: BUY_YES, BUY_NO, HOLD, or AVOID.
- Provide a confidence score from 0-100 and 2-3 concise reasons.
- Respond ONLY in valid JSON format: {"recommendation": "...", "confidence": ..., "summary": "...", "reasons": ["...", "..."]}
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
