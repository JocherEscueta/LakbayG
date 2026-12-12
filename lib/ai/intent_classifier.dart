import 'dart:convert';
import 'dart:math' as math;

import 'package:flutter/services.dart';

/// A prediction from LakbayG's local Multinomial Naive Bayes model.
///
/// [modelScore] is the normalized score derived from the model's log scores.
/// It is not a calibrated measure of real-world confidence.
class IntentPrediction {
  final String label;
  final double modelScore;

  const IntentPrediction({required this.label, required this.modelScore});
}

/// Runs the exported scikit-learn Multinomial Naive Bayes model in Dart.
///
/// The feature extraction must stay aligned with the Python training script:
/// lowercase ASCII alphanumeric tokens, with unigrams and adjacent bigrams.
class IntentClassifier {
  static const String defaultAssetPath =
      'assets/ai/intent_model_v2.json';

  static final RegExp _tokenPattern = RegExp(r'[a-z0-9]+');

  final List<String> _classes;
  final List<double> _classLogPrior;
  final Map<String, int> _vocabulary;
  final List<List<double>> _featureLogProb;

  IntentClassifier._({
    required List<String> classes,
    required List<double> classLogPrior,
    required Map<String, int> vocabulary,
    required List<List<double>> featureLogProb,
  })  : _classes = List.unmodifiable(classes),
        _classLogPrior = List.unmodifiable(classLogPrior),
        _vocabulary = Map.unmodifiable(vocabulary),
        _featureLogProb = List.unmodifiable(
          featureLogProb.map((row) => List<double>.unmodifiable(row)),
        );

  /// Loads the model bundled with the Flutter application.
  static Future<IntentClassifier> load({
    String assetPath = defaultAssetPath,
  }) async {
    final source = await rootBundle.loadString(assetPath);
    final decoded = jsonDecode(source);
    if (decoded is! Map<String, dynamic>) {
      throw const FormatException('The intent model must be a JSON object.');
    }
    return IntentClassifier.fromJson(decoded);
  }

  /// Builds a classifier from the JSON structure exported by train.py.
  factory IntentClassifier.fromJson(Map<String, dynamic> json) {
    if (json['format_version'] != 1) {
      throw const FormatException('Unsupported intent model format version.');
    }
    if (json['algorithm'] != 'Multinomial Naive Bayes') {
      throw const FormatException('Unexpected intent classification algorithm.');
    }

    final tokenization = json['tokenization'];
    if (tokenization is! Map<String, dynamic> ||
        tokenization['lowercase'] != true ||
        tokenization['token_pattern'] != r'(?u)\b[a-z0-9]+\b' ||
        tokenization['ngram_range'] is! List ||
        (tokenization['ngram_range'] as List).length != 2 ||
        (tokenization['ngram_range'] as List)[0] != 1 ||
        (tokenization['ngram_range'] as List)[1] != 2) {
      throw const FormatException(
        'The model uses unsupported tokenization settings.',
      );
    }

    final rawClasses = json['classes'];
    final rawPriors = json['class_log_prior'];
    final rawVocabulary = json['vocabulary'];
    final rawFeatureLogProb = json['feature_log_prob'];

    if (rawClasses is! List ||
        rawPriors is! List ||
        rawVocabulary is! Map ||
        rawFeatureLogProb is! List) {
      throw const FormatException('The intent model is missing required data.');
    }

    final classes = rawClasses.map((value) {
      if (value is! String || value.isEmpty) {
        throw const FormatException('Invalid class label in intent model.');
      }
      return value;
    }).toList();

    final classLogPrior = rawPriors.map((value) {
      if (value is! num || !value.toDouble().isFinite) {
        throw const FormatException('Invalid class prior in intent model.');
      }
      return value.toDouble();
    }).toList();

    final vocabulary = <String, int>{};
    for (final entry in rawVocabulary.entries) {
      if (entry.key is! String || entry.value is! int || entry.value < 0) {
        throw const FormatException('Invalid vocabulary entry in intent model.');
      }
      vocabulary[entry.key as String] = entry.value as int;
    }

    final featureLogProb = rawFeatureLogProb.map((rawRow) {
      if (rawRow is! List) {
        throw const FormatException('Invalid feature probability row.');
      }
      return rawRow.map((value) {
        if (value is! num || !value.toDouble().isFinite) {
          throw const FormatException('Invalid feature probability value.');
        }
        return value.toDouble();
      }).toList();
    }).toList();

    if (classes.isEmpty ||
        classes.length != classLogPrior.length ||
        classes.length != featureLogProb.length) {
      throw const FormatException('Inconsistent class dimensions in intent model.');
    }

    final featureCount = vocabulary.length;
    if (featureCount == 0 ||
        featureLogProb.any((row) => row.length != featureCount)) {
      throw const FormatException('Inconsistent vocabulary dimensions in intent model.');
    }

    final indices = vocabulary.values.toSet();
    if (indices.length != featureCount ||
        indices.any((index) => index >= featureCount)) {
      throw const FormatException('Vocabulary indices are not contiguous and unique.');
    }

    return IntentClassifier._(
      classes: classes,
      classLogPrior: classLogPrior,
      vocabulary: vocabulary,
      featureLogProb: featureLogProb,
    );
  }

  /// Predicts an intent label from a user description.
  ///
  /// Returns null for blank input or input with no words in the trained
  /// vocabulary. The caller should then keep the manual questionnaire available.
  IntentPrediction? predict(String input) {
    if (input.trim().isEmpty) return null;

    final tokens = _tokenPattern
        .allMatches(input.toLowerCase())
        .map((match) => match.group(0)!)
        .toList(growable: false);
    if (tokens.isEmpty) return null;

    // CountVectorizer uses term frequency. Build counts for unigrams and
    // adjacent bigrams, ignoring terms not present in the trained vocabulary.
    final featureCounts = <int, int>{};

    void addFeature(String term) {
      final index = _vocabulary[term];
      if (index != null) {
        featureCounts.update(index, (count) => count + 1, ifAbsent: () => 1);
      }
    }

    for (var i = 0; i < tokens.length; i++) {
      addFeature(tokens[i]);
      if (i > 0) {
        addFeature('${tokens[i - 1]} ${tokens[i]}');
      }
    }

    if (featureCounts.isEmpty) return null;

    final logScores = List<double>.generate(
      _classes.length,
      (classIndex) => _classLogPrior[classIndex],
    );

    for (final entry in featureCounts.entries) {
      for (var classIndex = 0; classIndex < _classes.length; classIndex++) {
        logScores[classIndex] +=
            _featureLogProb[classIndex][entry.key] * entry.value;
      }
    }

    var bestIndex = 0;
    for (var i = 1; i < logScores.length; i++) {
      if (logScores[i] > logScores[bestIndex]) bestIndex = i;
    }

    // Stable softmax of the log scores. This is a model-derived score, not a
    // calibrated confidence estimate and must not be used as an eligibility test.
    final maxScore = logScores.reduce(
      (left, right) => left > right ? left : right,
    );
    final exponentials = logScores.map((score) => math.exp(score - maxScore));
    final total = exponentials.fold<double>(0, (sum, value) => sum + value);
    final modelScore = math.exp(logScores[bestIndex] - maxScore) / total;

    return IntentPrediction(
      label: _classes[bestIndex],
      modelScore: modelScore,
    );
  }
}
