import 'package:flutter/material.dart';
import 'package:glassmorphism/glassmorphism.dart';

/// A wrapper widget to apply the "Liquid Glass" effect.
/// To apply everywhere, wrap your MaterialApp's builder with this.
class LiquidGlassWrapper extends StatelessWidget {
  final Widget child;
  final double blur;
  final double opacity;

  const LiquidGlassWrapper({
    super.key,
    required this.child,
    this.blur = 20,
    this.opacity = 0.1,
  });

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black, // Dark background makes glass pop
      body: GlassmorphicContainer(
        width: MediaQuery.of(context).size.width,
        height: MediaQuery.of(context).size.height,
        borderRadius: 0,
        blur: blur,
        alignment: Alignment.center,
        border: 1,
        linearGradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            Colors.white.withOpacity(opacity),
            Colors.white.withOpacity(0.05),
          ],
        ),
        borderGradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Colors.white24, Colors.white10],
        ),
        child: child,
      ),
    );
  }
}