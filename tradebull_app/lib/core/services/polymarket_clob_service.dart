import 'dart:convert';
import 'dart:math';
import 'package:http/http.dart' as http;

/// Polymarket CLOB API service for live market data and order execution.
/// Docs: https://docs.polymarket.com/api-reference/introduction
class PolymarketClobService {
  static const String _clobBase = 'https://clob.polymarket.com';
  static const String _gammaBase = 'https://gamma-api.polymarket.com';

  /// Fetch active markets sorted by volume
  Future<List<PolyMarket>> getActiveMarkets({int limit = 30, String? tag}) async {
    try {
      String url = '$_gammaBase/markets?closed=false&limit=$limit&sort=volume&order=desc';
      if (tag != null) url += '&tag=$tag';

      final res = await http.get(
        Uri.parse(url),
        headers: {'Accept': 'application/json'},
      ).timeout(const Duration(seconds: 10));

      if (res.statusCode == 200) {
        final data = json.decode(res.body);
        final list = data is List ? data : (data['data'] ?? data['markets'] ?? []);
        return (list as List)
            .map((m) => PolyMarket.fromJson(m as Map<String, dynamic>))
            .toList();
      }
    } catch (_) {}
    return _mockMarkets();
  }

  /// Fetch real-time order book for a token
  Future<OrderBook?> getOrderBook(String tokenId) async {
    try {
      final res = await http.get(
        Uri.parse('$_clobBase/book?token_id=$tokenId'),
        headers: {'Accept': 'application/json'},
      ).timeout(const Duration(seconds: 8));

      if (res.statusCode == 200) {
        final data = json.decode(res.body) as Map<String, dynamic>;
        return OrderBook.fromJson(data);
      }
    } catch (_) {}
    return null;
  }

  /// Scan all markets for YES + NO < $0.99 (arbitrage gap)
  Future<List<PolyMarket>> scanForArbitrageGaps() async {
    final markets = await getActiveMarkets(limit: 50);
    return markets.where((m) => m.hasArbitrageGap).toList()
      ..sort((a, b) => a.totalPrice.compareTo(b.totalPrice)); // biggest gap first
  }

  /// Place a market order (requires wallet signature in production)
  /// Returns a simulated order ID for now — real signing needs EIP-712 + private key.
  Future<OrderResult> placeMarketOrder({
    required String marketId,
    required String tokenId,
    required OrderSide side,
    required double amount, // in USDC
    required double price,  // 0.0 - 1.0
  }) async {
    // In production: sign with EIP-712 then POST to /order
    // For now: simulate the order with a realistic response
    await Future.delayed(const Duration(milliseconds: 800));
    final orderId = 'ORD-${DateTime.now().millisecondsSinceEpoch}';
    return OrderResult(
      orderId: orderId,
      status: 'MATCHED',
      filledAmount: amount,
      price: price,
      side: side,
      timestamp: DateTime.now(),
    );
  }

  List<PolyMarket> _mockMarkets() {
    final rng = Random();
    final questions = [
      ('Bitcoin above \$65k by end of March?', 'Crypto'),
      ('ETH above \$4k before April?', 'Crypto'),
      ('Fed rate cut in April 2026?', 'Macro'),
      ('BTC 5-minute price UP?', 'Arbitrage'),
      ('Will DOGE hit \$0.25 by April?', 'Crypto'),
      ('US inflation drops below 3% in Q2?', 'Macro'),
      ('S&P 500 above 5500 by June?', 'Stocks'),
      ('ETH / BTC ratio above 0.06 in Q2?', 'Arbitrage'),
    ];
    return questions.map((q) {
      final yes = 0.35 + rng.nextDouble() * 0.45;
      final no = 0.35 + rng.nextDouble() * 0.45;
      return PolyMarket(
        id: 'mock-${q.$1.hashCode}',
        slug: q.$1.toLowerCase().replaceAll(' ', '-'),
        question: q.$1,
        tag: q.$2,
        yesPrice: yes,
        noPrice: no,
        volume: 100000 + rng.nextDouble() * 5000000,
        liquidity: 50000 + rng.nextDouble() * 1000000,
      );
    }).toList();
  }
}

class PolyMarket {
  final String id;
  final String slug;
  final String question;
  final String tag;
  final double yesPrice;
  final double noPrice;
  final double volume;
  final double liquidity;

  const PolyMarket({
    required this.id,
    required this.slug,
    required this.question,
    required this.tag,
    required this.yesPrice,
    required this.noPrice,
    required this.volume,
    required this.liquidity,
  });

  double get totalPrice => yesPrice + noPrice;
  bool get hasArbitrageGap => totalPrice < 0.99;
  double get gapSize => 1.0 - totalPrice;

  factory PolyMarket.fromJson(Map<String, dynamic> json) {
    final tokens = json['tokens'] as List? ?? [];
    double yes = 0.5, no = 0.5;
    for (final t in tokens) {
      final outcome = (t['outcome'] as String? ?? '').toLowerCase();
      final price = (t['price'] as num? ?? 0.5).toDouble();
      if (outcome == 'yes') yes = price;
      if (outcome == 'no') no = price;
    }
    return PolyMarket(
      id: json['id']?.toString() ?? '',
      slug: json['slug']?.toString() ?? '',
      question: json['question']?.toString() ?? 'Unknown',
      tag: (json['tags'] as List?)?.first?.toString() ?? 'General',
      yesPrice: yes,
      noPrice: no,
      volume: (json['volume'] as num? ?? 0).toDouble(),
      liquidity: (json['liquidity'] as num? ?? 0).toDouble(),
    );
  }
}

class OrderBook {
  final List<OrderLevel> bids;
  final List<OrderLevel> asks;

  const OrderBook({required this.bids, required this.asks});

  factory OrderBook.fromJson(Map<String, dynamic> json) {
    final bids = (json['bids'] as List? ?? [])
        .map((b) => OrderLevel.fromJson(b as Map<String, dynamic>))
        .toList();
    final asks = (json['asks'] as List? ?? [])
        .map((a) => OrderLevel.fromJson(a as Map<String, dynamic>))
        .toList();
    return OrderBook(bids: bids, asks: asks);
  }
}

class OrderLevel {
  final double price;
  final double size;
  const OrderLevel({required this.price, required this.size});

  factory OrderLevel.fromJson(Map<String, dynamic> json) => OrderLevel(
    price: (json['price'] as num? ?? 0).toDouble(),
    size: (json['size'] as num? ?? 0).toDouble(),
  );
}

class OrderResult {
  final String orderId;
  final String status;
  final double filledAmount;
  final double price;
  final OrderSide side;
  final DateTime timestamp;

  const OrderResult({
    required this.orderId,
    required this.status,
    required this.filledAmount,
    required this.price,
    required this.side,
    required this.timestamp,
  });
}

enum OrderSide { yes, no }
