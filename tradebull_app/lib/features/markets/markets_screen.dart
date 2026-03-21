import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/market_chart.dart';
import '../../core/services/coinmarketcap_service.dart';

class MarketsScreen extends ConsumerStatefulWidget {
  const MarketsScreen({super.key});

  @override
  ConsumerState<MarketsScreen> createState() => _MarketsScreenState();
}

class _MarketsScreenState extends ConsumerState<MarketsScreen> {
  final _cmcService = CoinMarketCapService();
  List<CoinMarketCapQuote> _quotes = [];
  bool _isLoading = true;
  String _searchQuery = '';

  final List<Map<String, dynamic>> _polymarkets = [
    {
      'question': 'Bitcoin above \$65k by end of March?',
      'yes': 0.72, 'no': 0.28, 'volume': '\$2.4M', 'isUp': true,
      'tag': 'Crypto',
    },
    {
      'question': 'ETH above \$4k before April?',
      'yes': 0.41, 'no': 0.59, 'volume': '\$1.1M', 'isUp': false,
      'tag': 'Crypto',
    },
    {
      'question': 'Fed rate cut in April 2026?',
      'yes': 0.28, 'no': 0.72, 'volume': '\$8.3M', 'isUp': false,
      'tag': 'Macro',
    },
    {
      'question': 'BTC 5min price UP?',
      'yes': 0.53, 'no': 0.47, 'volume': '\$320K', 'isUp': true,
      'tag': 'Arbitrage',
    },
    {
      'question': 'Will DOGE hit \$0.25 by April?',
      'yes': 0.64, 'no': 0.36, 'volume': '\$560K', 'isUp': true,
      'tag': 'Crypto',
    },
    {
      'question': 'Will US inflation drop below 3% in Q2?',
      'yes': 0.47, 'no': 0.53, 'volume': '\$3.1M', 'isUp': false,
      'tag': 'Macro',
    },
  ];

  @override
  void initState() {
    super.initState();
    _loadQuotes();
  }

  Future<void> _loadQuotes() async {
    final quotes = await _cmcService.getTopCryptos(limit: 20);
    if (mounted) setState(() { _quotes = quotes; _isLoading = false; });
  }

  List<Map<String, dynamic>> get _filteredMarkets {
    if (_searchQuery.isEmpty) return _polymarkets;
    return _polymarkets.where((m) =>
      (m['question'] as String).toLowerCase().contains(_searchQuery.toLowerCase()) ||
      (m['tag'] as String).toLowerCase().contains(_searchQuery.toLowerCase())
    ).toList();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        backgroundColor: theme.scaffoldBackgroundColor,
        elevation: 0,
        title: const Text('Markets', style: TextStyle(fontWeight: FontWeight.bold)),
        centerTitle: false,
      ),
      body: SafeArea(
        child: CustomScrollView(
          slivers: [
            // Search bar
            SliverToBoxAdapter(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(20, 8, 20, 0),
                child: TextField(
                  onChanged: (v) => setState(() => _searchQuery = v),
                  decoration: InputDecoration(
                    hintText: 'Search markets...',
                    prefixIcon: const Icon(Icons.search, size: 20),
                    filled: true,
                    fillColor: theme.brightness == Brightness.dark
                        ? Colors.white.withOpacity(0.06)
                        : Colors.black.withOpacity(0.04),
                    border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(14),
                      borderSide: BorderSide.none,
                    ),
                    contentPadding: const EdgeInsets.symmetric(vertical: 12),
                  ),
                ),
              ),
            ),

            // Live Prices Strip
            if (!_isLoading && _quotes.isNotEmpty)
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(0, 20, 0, 0),
                  child: SizedBox(
                    height: 72,
                    child: ListView.separated(
                      scrollDirection: Axis.horizontal,
                      padding: const EdgeInsets.symmetric(horizontal: 20),
                      itemCount: _quotes.take(10).length,
                      separatorBuilder: (_, __) => const SizedBox(width: 10),
                      itemBuilder: (ctx, i) {
                        final q = _quotes[i];
                        final isUp = q.change24h >= 0;
                        return AppCard(
                          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                          child: Column(
                            mainAxisAlignment: MainAxisAlignment.center,
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(q.symbol, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 12)),
                              const SizedBox(height: 2),
                              Text(
                                '\$${q.price >= 1000 ? '${(q.price / 1000).toStringAsFixed(1)}K' : q.price.toStringAsFixed(2)}',
                                style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                              ),
                              Text(
                                '${isUp ? '+' : ''}${q.change24h.toStringAsFixed(1)}%',
                                style: TextStyle(
                                  fontSize: 10,
                                  color: isUp ? AppTheme.success : AppTheme.error,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                            ],
                          ),
                        );
                      },
                    ),
                  ),
                ),
              ),

            // Sections header
            SliverToBoxAdapter(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(20, 28, 20, 12),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: const [
                    Text('Prediction Markets', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                  ],
                ),
              ),
            ),

            // Market Cards (Polymarket-style)
            SliverPadding(
              padding: const EdgeInsets.symmetric(horizontal: 20),
              sliver: SliverList(
                delegate: SliverChildBuilderDelegate(
                  (ctx, i) {
                    final m = _filteredMarkets[i];
                    return Padding(
                      padding: const EdgeInsets.only(bottom: 16),
                      child: _PolymarketCard(market: m),
                    );
                  },
                  childCount: _filteredMarkets.length,
                ),
              ),
            ),

            const SliverToBoxAdapter(child: SizedBox(height: 40)),
          ],
        ),
      ),
    );
  }
}

class _PolymarketCard extends StatelessWidget {
  final Map<String, dynamic> market;
  const _PolymarketCard({required this.market});

  @override
  Widget build(BuildContext context) {
    final yes = market['yes'] as double;
    final no = market['no'] as double;
    final isUp = market['isUp'] as bool;
    final tag = market['tag'] as String;

    final tagColor = tag == 'Arbitrage'
        ? AppTheme.primary
        : tag == 'Macro' ? Colors.amber : Colors.teal;

    return AppCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: BoxDecoration(
                  color: tagColor.withOpacity(0.1),
                  borderRadius: BorderRadius.circular(6),
                ),
                child: Text(tag, style: TextStyle(color: tagColor, fontSize: 10, fontWeight: FontWeight.bold)),
              ),
              const Spacer(),
              Text('Vol: ${market['volume']}', style: const TextStyle(color: Colors.grey, fontSize: 11)),
            ],
          ),
          const SizedBox(height: 12),

          MarketProbabilityChart(
            marketTitle: market['question'] as String,
            yesPrice: yes,
            noPrice: no,
            isUp: isUp,
          ),

          const SizedBox(height: 16),

          // Polymarket-style Buy buttons
          Row(
            children: [
              Expanded(
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppTheme.success.withOpacity(0.12),
                    foregroundColor: AppTheme.success,
                    elevation: 0,
                    padding: const EdgeInsets.symmetric(vertical: 10),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                  ),
                  onPressed: () {},
                  child: Text('Buy YES ${(yes * 100).toStringAsFixed(0)}¢',
                      style: const TextStyle(fontWeight: FontWeight.bold)),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppTheme.error.withOpacity(0.12),
                    foregroundColor: AppTheme.error,
                    elevation: 0,
                    padding: const EdgeInsets.symmetric(vertical: 10),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                  ),
                  onPressed: () {},
                  child: Text('Buy NO ${(no * 100).toStringAsFixed(0)}¢',
                      style: const TextStyle(fontWeight: FontWeight.bold)),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
