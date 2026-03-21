import 'dart:convert';
import 'package:http/http.dart' as http;

/// Sends alerts and trade notifications to a Telegram bot.
class TelegramService {
  final String botToken;
  final String chatId;

  static const String _baseUrl = 'https://api.telegram.org';

  TelegramService({required this.botToken, required this.chatId});

  bool get isConfigured => botToken.isNotEmpty && chatId.isNotEmpty;

  /// Send a plain text message
  Future<bool> sendMessage(String text) async {
    if (!isConfigured) return false;
    try {
      final res = await http.post(
        Uri.parse('$_baseUrl/bot$botToken/sendMessage'),
        headers: {'Content-Type': 'application/json'},
        body: json.encode({
          'chat_id': chatId,
          'text': text,
          'parse_mode': 'HTML',
          'disable_web_page_preview': true,
        }),
      ).timeout(const Duration(seconds: 8));
      return res.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  /// Alert: arbitrage gap detected
  Future<bool> alertArbitrageGap({
    required String marketQuestion,
    required double yesPrice,
    required double noPrice,
    required double gapSize,
  }) {
    final pct = (gapSize * 100).toStringAsFixed(1);
    final msg = '''
🎯 <b>ARBITRAGE GAP DETECTED</b>

📋 Market: <i>${marketQuestion.replaceAll('&', '&amp;')}</i>

💚 YES: ${(yesPrice * 100).toStringAsFixed(1)}¢
❤️ NO: ${(noPrice * 100).toStringAsFixed(1)}¢
💰 GAP: <b>$pct¢</b>

⚡ TradeBull AI is scanning entry conditions...
''';
    return sendMessage(msg);
  }

  /// Alert: AI made a trade decision
  Future<bool> alertAIDecision({
    required String signal,
    required String marketQuestion,
    required int confidence,
    required List<String> reasons,
  }) {
    final emoji = signal == 'BUY_YES'
        ? '🟢' : signal == 'BUY_NO'
        ? '🔴' : signal == 'HOLD'
        ? '🟡' : '⚫';

    final reasonText = reasons.map((r) => '• $r').join('\n');
    final msg = '''
$emoji <b>AI DECISION: $signal</b>

📋 <i>${marketQuestion.replaceAll('&', '&amp;')}</i>
🧠 Confidence: <b>$confidence%</b>

<b>Reasons:</b>
$reasonText
''';
    return sendMessage(msg);
  }

  /// Alert: trade executed
  Future<bool> alertTradeExecuted({
    required String marketQuestion,
    required String side,
    required double price,
    required double amount,
  }) {
    final emoji = side == 'YES' ? '🟢' : '🔴';
    final msg = '''
$emoji <b>TRADE EXECUTED</b>

📋 <i>${marketQuestion.replaceAll('&', '&amp;')}</i>
💹 Side: <b>$side</b> @ ${(price * 100).toStringAsFixed(1)}¢
💵 Amount: <b>\$${amount.toStringAsFixed(2)}</b>

🤖 TradeBull AI executed this trade automatically.
''';
    return sendMessage(msg);
  }

  /// Alert: bear market protection triggered
  Future<bool> alertBearGuard({required String reason}) {
    final msg = '''
🐻 <b>BEAR GUARD ACTIVATED</b>

Scanner paused — <i>$reason</i>

All positions are being evaluated. AI will resume when conditions improve.
''';
    return sendMessage(msg);
  }

  /// Test the bot connection
  Future<bool> testConnection() => sendMessage(
    '✅ <b>TradeBull AI connected successfully!</b>\n\nYour alerts will appear here.',
  );
}
