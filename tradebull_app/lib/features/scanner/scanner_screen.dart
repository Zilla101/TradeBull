import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/app_card.dart';
import '../../core/services/polymarket_scanner_service.dart';
import '../../core/services/coinmarketcap_service.dart';

class ScannerScreen extends ConsumerStatefulWidget {
  const ScannerScreen({super.key});

  @override
  ConsumerState<ScannerScreen> createState() => _ScannerScreenState();
}

class _ScannerScreenState extends ConsumerState<ScannerScreen> {
  bool _isScanning = false;
  final List<ScannerEvent> _events = [];
  final CoinMarketCapService _cmcService = CoinMarketCapService(apiKey: 'demo');
  List<CoinMarketCapQuote> _quotes = [];
  Timer? _quoteTimer;

  @override
  void initState() {
    super.initState();
    _loadMockEvents();
    _loadQuotes();
    _quoteTimer = Timer.periodic(const Duration(seconds: 30), (_) => _loadQuotes());
  }

  @override
  void dispose() {
    _quoteTimer?.cancel();
    super.dispose();
  }

  void _loadMockEvents() {
    final service = PolymarketScannerService();
    setState(() => _events.addAll(service.generateMockEvents()));
  }

  Future<void> _loadQuotes() async {
    final quotes = await _cmcService.getQuotes(['BTC', 'ETH', 'SOL', 'BNB']);
    if (mounted) setState(() => _quotes = quotes);
  }

  void _toggleScanner() {
    setState(() => _isScanning = !_isScanning);
    if (_isScanning) {
      // Add a live event simulation
      Future.delayed(const Duration(seconds: 2), () {
        if (!mounted) return;
        setState(() {
          _events.insert(0, ScannerEvent(
            message: '🟢 Scanner started. Monitoring Polymarket 5-min BTC and ETH markets...',
            isError: false,
            time: DateTime.now(),
          ));
        });
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        backgroundColor: theme.scaffoldBackgroundColor,
        elevation: 0,
        title: const Text('AI Scanner', style: TextStyle(fontWeight: FontWeight.bold)),
        centerTitle: false,
        actions: [
          Container(
            margin: const EdgeInsets.symmetric(vertical: 10, horizontal: 16),
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
            decoration: BoxDecoration(
              color: _isScanning ? AppTheme.success.withOpacity(0.1) : Colors.grey.withOpacity(0.1),
              borderRadius: BorderRadius.circular(16),
            ),
            child: Row(
              children: [
                Container(
                  width: 8, height: 8,
                  decoration: BoxDecoration(
                    color: _isScanning ? AppTheme.success : Colors.grey,
                    shape: BoxShape.circle,
                  ),
                ),
                const SizedBox(width: 6),
                Text(
                  _isScanning ? 'LIVE' : 'PAUSED',
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.bold,
                    color: _isScanning ? AppTheme.success : Colors.grey,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Market Prices Strip
              if (_quotes.isNotEmpty) ...[
                SizedBox(
                  height: 80,
                  child: ListView.separated(
                    scrollDirection: Axis.horizontal,
                    itemCount: _quotes.length,
                    separatorBuilder: (_, __) => const SizedBox(width: 12),
                    itemBuilder: (context, i) => _QuoteChip(quote: _quotes[i]),
                  ),
                ),
                const SizedBox(height: 24),
              ],

              // Scanner Start/Stop
              AppCard(
                border: Border.all(
                  color: _isScanning ? AppTheme.primary.withOpacity(0.3) : Colors.transparent,
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: const [
                            Text('Polymarket Bot', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
                            SizedBox(height: 2),
                            Text('YES + NO arbitrage scanner', style: TextStyle(color: Colors.grey, fontSize: 13)),
                          ],
                        ),
                        Switch(
                          value: _isScanning,
                          activeColor: AppTheme.primary,
                          onChanged: (_) => _toggleScanner(),
                        ),
                      ],
                    ),
                    if (_isScanning) ...[
                      const SizedBox(height: 12),
                      LinearProgressIndicator(
                        backgroundColor: Colors.grey.withOpacity(0.2),
                        valueColor: const AlwaysStoppedAnimation<Color>(AppTheme.primary),
                      ),
                      const SizedBox(height: 8),
                      const Text('Scanning BTC & ETH 5-min markets...', style: TextStyle(color: Colors.grey, fontSize: 12)),
                    ],
                  ],
                ),
              ),

              const SizedBox(height: 24),

              // Strategy Settings
              const Text(
                'STRATEGY',
                style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5),
              ),
              const SizedBox(height: 12),
              _StrategyItem(label: 'Arbitrage Mode', sublabel: 'YES + NO gap detection', isOn: true),
              const SizedBox(height: 8),
              _StrategyItem(label: 'False Breakout Guard', sublabel: 'Trades against momentum fakeouts', isOn: true),
              const SizedBox(height: 8),
              _StrategyItem(label: 'FOMC Pause Mode', sublabel: 'Halts trading during Fed events', isOn: true),
              const SizedBox(height: 8),
              _StrategyItem(label: 'Bear Market Protection', sublabel: 'Reduces positions in downtrends', isOn: false),

              const SizedBox(height: 24),

              // Event Log
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: const [
                  Text(
                    'SCAN LOG',
                    style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              for (final event in _events) ...[
                _EventLogItem(event: event),
                const SizedBox(height: 8),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _QuoteChip extends StatelessWidget {
  final CoinMarketCapQuote quote;
  const _QuoteChip({required this.quote});

  @override
  Widget build(BuildContext context) {
    final isUp = quote.change24h >= 0;
    return AppCard(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(quote.symbol, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
          const SizedBox(height: 4),
          Text('\$${quote.price >= 1000 ? (quote.price / 1000).toStringAsFixed(1) + 'K' : quote.price.toStringAsFixed(2)}',
              style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14)),
          const SizedBox(height: 2),
          Text(
            '${isUp ? '+' : ''}${quote.change24h.toStringAsFixed(1)}%',
            style: TextStyle(fontSize: 11, color: isUp ? AppTheme.success : AppTheme.error, fontWeight: FontWeight.bold),
          ),
        ],
      ),
    );
  }
}

class _StrategyItem extends StatefulWidget {
  final String label;
  final String sublabel;
  final bool isOn;

  const _StrategyItem({required this.label, required this.sublabel, required this.isOn});

  @override
  State<_StrategyItem> createState() => _StrategyItemState();
}

class _StrategyItemState extends State<_StrategyItem> {
  late bool _isOn;

  @override
  void initState() {
    super.initState();
    _isOn = widget.isOn;
  }

  @override
  Widget build(BuildContext context) {
    return AppCard(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(widget.label, style: const TextStyle(fontWeight: FontWeight.w600)),
                Text(widget.sublabel, style: const TextStyle(fontSize: 12, color: Colors.grey)),
              ],
            ),
          ),
          Switch(
            value: _isOn,
            activeColor: AppTheme.primary,
            onChanged: (v) => setState(() => _isOn = v),
          ),
        ],
      ),
    );
  }
}

class _EventLogItem extends StatelessWidget {
  final ScannerEvent event;
  const _EventLogItem({required this.event});

  @override
  Widget build(BuildContext context) {
    final time = '${event.time.hour}:${event.time.minute.toString().padLeft(2, '0')}';
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(time, style: const TextStyle(color: Colors.grey, fontSize: 11, height: 1.8)),
        const SizedBox(width: 12),
        Expanded(
          child: Text(
            event.message,
            style: TextStyle(fontSize: 13, color: event.isError ? AppTheme.error : null),
          ),
        ),
      ],
    );
  }
}
