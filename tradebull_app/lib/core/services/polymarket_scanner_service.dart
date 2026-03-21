import 'dart:convert';
import 'dart:math';
import 'package:http/http.dart' as http;

/// Represents a single Polymarket prediction market
class PolymarketMarket {
  final String id;
  final String question;
  final double yesPrice;
  final double noPrice;
  final double totalPrice;
  final double volume;
  final bool hasArbitrageGap;

  const PolymarketMarket({
    required this.id,
    required this.question,
    required this.yesPrice,
    required this.noPrice,
    required this.totalPrice,
    required this.volume,
    required this.hasArbitrageGap,
  });

  factory PolymarketMarket.fromJson(Map<String, dynamic> json) {
    final yesPrice = (json['bestAsk'] ?? 0.5) as double;
    final noPrice = 1.0 - (json['bestBid'] ?? 0.5) as double;
    final total = yesPrice + noPrice;
    return PolymarketMarket(
      id: json['id']?.toString() ?? '',
      question: json['question']?.toString() ?? 'Unknown Market',
      yesPrice: yesPrice,
      noPrice: noPrice,
      totalPrice: total,
      volume: (json['volume'] ?? 0.0) as double,
      hasArbitrageGap: total < 0.99,
    );
  }
}

/// The core Polymarket scanner service for the TradeBull AI bot.
/// Scans for arbitrage opportunities where YES + NO < $1.
class PolymarketScannerService {
  static const String _baseUrl = 'https://gamma-api.polymarket.com';
  static const String _clobUrl = 'https://clob.polymarket.com';

  bool _isRunning = false;
  final List<PolymarketMarket> _opportunities = [];
  final List<ScannerEvent> _eventLog = [];

  bool get isRunning => _isRunning;
  List<PolymarketMarket> get opportunities => List.unmodifiable(_opportunities);
  List<ScannerEvent> get eventLog => List.unmodifiable(_eventLog);

  /// Starts the live scanner loop
  void start() {
    _isRunning = true;
    _scanLoop();
  }

  /// Stops the scanner loop
  void stop() {
    _isRunning = false;
  }

  void _scanLoop() async {
    while (_isRunning) {
      try {
        await _scanMarkets();
      } catch (e) {
        _log('Error during scan: $e', isError: true);
      }
      await Future.delayed(const Duration(seconds: 10));
    }
  }

  Future<void> _scanMarkets() async {
    _log('Scanning for arbitrage gaps...');
    // Fetch 5-minute BTC & ETH markets
    final response = await http.get(
      Uri.parse('$_baseUrl/markets?tag=crypto&closed=false&limit=30'),
      headers: {'Accept': 'application/json'},
    ).timeout(const Duration(seconds: 8));

    if (response.statusCode == 200) {
      final List<dynamic> data = json.decode(response.body);
      final markets = data.map((m) => PolymarketMarket.fromJson(m as Map<String, dynamic>)).toList();
      final gaps = markets.where((m) => m.hasArbitrageGap).toList();

      _opportunities
        ..clear()
        ..addAll(gaps);

      if (gaps.isEmpty) {
        _log('No arbitrage gaps found. Markets are fairly priced.');
      } else {
        for (final gap in gaps) {
          final profit = ((1.0 - gap.totalPrice) * 100).toStringAsFixed(2);
          _log('🎯 GAP: "${gap.question}" — YES+NO=\$${gap.totalPrice.toStringAsFixed(3)} (Gap: $profit¢)');
        }
      }
    } else {
      _log('Failed to fetch markets (HTTP ${response.statusCode})', isError: true);
    }
  }

  void _log(String message, {bool isError = false}) {
    _eventLog.insert(0, ScannerEvent(message: message, isError: isError, time: DateTime.now()));
    if (_eventLog.length > 50) _eventLog.removeLast();
  }

  /// Generates a mock list of scanner events for UI testing purposes
  List<ScannerEvent> generateMockEvents() {
    final rng = Random();
    return List.generate(8, (i) {
      final yes = 0.45 + rng.nextDouble() * 0.1;
      final no = 0.45 + rng.nextDouble() * 0.1;
      final total = yes + no;
      final isGap = total < 0.99;
      return ScannerEvent(
        message: isGap
            ? '🎯 GAP: "BTC above \$65k 5min" — YES+NO=\$${total.toStringAsFixed(3)}'
            : '✅ "ETH 3-day high" — YES+NO=\$${total.toStringAsFixed(3)} (No gap)',
        isError: false,
        time: DateTime.now().subtract(Duration(minutes: i * 2 + rng.nextInt(5))),
      );
    });
  }
}

class ScannerEvent {
  final String message;
  final bool isError;
  final DateTime time;

  const ScannerEvent({required this.message, required this.isError, required this.time});
}
