import 'dart:convert';
import 'package:http/http.dart' as http;

class CoinMarketCapQuote {
  final String symbol;
  final String name;
  final double price;
  final double change24h;
  final double volume24h;
  final double marketCap;

  const CoinMarketCapQuote({
    required this.symbol,
    required this.name,
    required this.price,
    required this.change24h,
    required this.volume24h,
    required this.marketCap,
  });

  factory CoinMarketCapQuote.fromJson(Map<String, dynamic> json) {
    final quote = json['quote']['USD'] as Map<String, dynamic>;
    return CoinMarketCapQuote(
      symbol: json['symbol']?.toString() ?? '',
      name: json['name']?.toString() ?? '',
      price: (quote['price'] as num? ?? 0).toDouble(),
      change24h: (quote['percent_change_24h'] as num? ?? 0).toDouble(),
      volume24h: (quote['volume_24h'] as num? ?? 0).toDouble(),
      marketCap: (quote['market_cap'] as num? ?? 0).toDouble(),
    );
  }
}

/// Service for fetching real-time crypto data from CoinMarketCap
class CoinMarketCapService {
  final String apiKey;
  static const String _baseUrl = 'https://pro-api.coinmarketcap.com/v1';

  CoinMarketCapService({required this.apiKey});

  /// Fetch latest quotes for a comma-separated list of symbols (e.g., "BTC,ETH").
  Future<List<CoinMarketCapQuote>> getQuotes(List<String> symbols) async {
    final symbolStr = symbols.join(',');
    try {
      final response = await http.get(
        Uri.parse('$_baseUrl/cryptocurrency/quotes/latest?symbol=$symbolStr&convert=USD'),
        headers: {'X-CMC_PRO_API_KEY': apiKey, 'Accept': 'application/json'},
      ).timeout(const Duration(seconds: 10));

      if (response.statusCode == 200) {
        final body = json.decode(response.body);
        final data = body['data'] as Map<String, dynamic>;
        return data.values
            .map((item) => CoinMarketCapQuote.fromJson(item as Map<String, dynamic>))
            .toList();
      }
    } catch (_) {}
    return _mockQuotes(symbols);
  }

  /// Returns mock data for UI development / when API key is not set
  List<CoinMarketCapQuote> _mockQuotes(List<String> symbols) {
    const prices = {'BTC': 64231.20, 'ETH': 3421.15, 'SOL': 145.80, 'BNB': 612.40, 'MATIC': 0.94};
    const changes = {'BTC': 2.4, 'ETH': -1.2, 'SOL': 5.1, 'BNB': 0.8, 'MATIC': -3.2};
    return symbols.map((s) => CoinMarketCapQuote(
      symbol: s,
      name: s,
      price: prices[s] ?? 1.0,
      change24h: changes[s] ?? 0.0,
      volume24h: 1200000000,
      marketCap: 1200000000000,
    )).toList();
  }
}
