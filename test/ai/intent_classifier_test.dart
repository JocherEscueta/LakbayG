import 'package:flutter_test/flutter_test.dart';
import 'package:tudok/ai/intent_classifier.dart';

Map<String, dynamic> _sampleModel() => {
      'format_version': 1,
      'algorithm': 'Multinomial Naive Bayes',
      'tokenization': {
        'lowercase': true,
        'token_pattern': r'(?u)\b[a-z0-9]+\b',
        'ngram_range': [1, 2],
      },
      'classes': ['birth_record', 'other_referral'],
      'class_log_prior': [-0.6931471805599453, -0.6931471805599453],
      'vocabulary': {
        'birth': 0,
        'certificate': 1,
        'birth certificate': 2,
        'land': 3,
        'title': 4,
        'land title': 5,
      },
      'feature_log_prob': [
        [-0.2, -0.2, -0.1, -2.0, -2.0, -2.0],
        [-2.0, -2.0, -2.0, -0.2, -0.2, -0.1],
      ],
    };

void main() {
  group('IntentClassifier', () {
    late IntentClassifier classifier;

    setUp(() {
      classifier = IntentClassifier.fromJson(_sampleModel());
    });

    test('classifies a known birth-record phrase', () {
      final prediction = classifier.predict('BIRTH CERTIFICATE');

      expect(prediction, isNotNull);
      expect(prediction!.label, 'birth_record');
      expect(prediction.modelScore, greaterThan(0.5));
    });

    test('classifies a known unsupported-service phrase', () {
      final prediction = classifier.predict('Land title');

      expect(prediction, isNotNull);
      expect(prediction!.label, 'other_referral');
      expect(prediction.modelScore, greaterThan(0.5));
    });

    test('returns null for blank input', () {
      expect(classifier.predict('   '), isNull);
    });

    test('returns null when no tokens exist in the vocabulary', () {
      expect(classifier.predict('unseen phrase'), isNull);
    });

    test('rejects unsupported tokenization settings', () {
      final model = _sampleModel();
      (model['tokenization'] as Map<String, dynamic>)['ngram_range'] = [1, 3];

      expect(
        () => IntentClassifier.fromJson(model),
        throwsFormatException,
      );
    });
  });
}
