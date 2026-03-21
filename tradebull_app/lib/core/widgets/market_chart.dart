import 'dart:math';
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import '../../core/theme/app_theme.dart';

/// Polymarket-style probability chart for a YES/NO market.
/// Shows the YES price line over time (0–1 range like Polymarket).
class MarketProbabilityChart extends StatelessWidget {
  final String marketTitle;
  final double yesPrice;
  final double noPrice;
  final List<FlSpot>? yesPriceHistory;
  final bool isUp;

  const MarketProbabilityChart({
    super.key,
    required this.marketTitle,
    required this.yesPrice,
    required this.noPrice,
    this.yesPriceHistory,
    this.isUp = true,
  });

  List<FlSpot> _generateMockHistory() {
    final rng = Random();
    final base = yesPrice;
    return List.generate(30, (i) {
      final noise = (rng.nextDouble() - 0.5) * 0.08;
      final trend = isUp ? i * 0.003 : -i * 0.002;
      return FlSpot(i.toDouble(), (base + noise + trend).clamp(0.05, 0.95));
    });
  }

  @override
  Widget build(BuildContext context) {
    final spots = yesPriceHistory ?? _generateMockHistory();
    final lineColor = isUp ? AppTheme.success : AppTheme.error;
    final yesPercent = (yesPrice * 100).toStringAsFixed(0);
    final noPercent = (noPrice * 100).toStringAsFixed(0);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Header row (like Polymarket)
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Expanded(
              child: Text(
                marketTitle,
                style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
              ),
            ),
            const SizedBox(width: 12),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(
                  '$yesPercent¢',
                  style: TextStyle(
                    color: lineColor,
                    fontWeight: FontWeight.w800,
                    fontSize: 20,
                  ),
                ),
                Text('YES', style: TextStyle(color: lineColor, fontSize: 11)),
              ],
            ),
          ],
        ),
        const SizedBox(height: 16),

        // Probability Line Chart
        SizedBox(
          height: 100,
          child: LineChart(
            LineChartData(
              gridData: FlGridData(show: false),
              titlesData: FlTitlesData(show: false),
              borderData: FlBorderData(show: false),
              minY: 0,
              maxY: 1,
              lineBarsData: [
                LineChartBarData(
                  spots: spots,
                  isCurved: true,
                  color: lineColor,
                  barWidth: 2.5,
                  dotData: FlDotData(show: false),
                  belowBarData: BarAreaData(
                    show: true,
                    color: lineColor.withOpacity(0.08),
                  ),
                ),
              ],
            ),
          ),
        ),

        const SizedBox(height: 12),

        // YES / NO probability bars (like Polymarket)
        Row(
          children: [
            Expanded(
              flex: (yesPrice * 100).toInt(),
              child: Container(
                height: 6,
                decoration: BoxDecoration(
                  color: AppTheme.success,
                  borderRadius: const BorderRadius.only(
                    topLeft: Radius.circular(3),
                    bottomLeft: Radius.circular(3),
                  ),
                ),
              ),
            ),
            Expanded(
              flex: (noPrice * 100).toInt(),
              child: Container(
                height: 6,
                decoration: BoxDecoration(
                  color: AppTheme.error,
                  borderRadius: const BorderRadius.only(
                    topRight: Radius.circular(3),
                    bottomRight: Radius.circular(3),
                  ),
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 6),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text('YES $yesPercent¢', style: const TextStyle(color: AppTheme.success, fontSize: 12, fontWeight: FontWeight.bold)),
            Text('NO $noPercent¢', style: const TextStyle(color: AppTheme.error, fontSize: 12, fontWeight: FontWeight.bold)),
          ],
        ),
      ],
    );
  }
}

/// Mini sparkline chart for price tickers (used in the Markets list).
class PriceSparkline extends StatelessWidget {
  final List<double> prices;
  final bool isUp;

  const PriceSparkline({super.key, required this.prices, required this.isUp});

  @override
  Widget build(BuildContext context) {
    if (prices.isEmpty) return const SizedBox(width: 60);

    final spots = prices.asMap().entries
        .map((e) => FlSpot(e.key.toDouble(), e.value))
        .toList();

    return SizedBox(
      width: 60,
      height: 32,
      child: LineChart(
        LineChartData(
          gridData: FlGridData(show: false),
          titlesData: FlTitlesData(show: false),
          borderData: FlBorderData(show: false),
          lineBarsData: [
            LineChartBarData(
              spots: spots,
              isCurved: true,
              color: isUp ? AppTheme.success : AppTheme.error,
              barWidth: 1.5,
              dotData: FlDotData(show: false),
              belowBarData: BarAreaData(show: false),
            ),
          ],
        ),
      ),
    );
  }
}
