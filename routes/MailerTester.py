import numpy as np
import pandas as pd
import json
import os

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(CURRENT_DIR, "word_freq.json")) as f1:
    word_freq = json.load(f1)

with open(os.path.join(CURRENT_DIR, "class_freq.json")) as f2:
    class_freq = json.load(f2)

def naive_bayes_classifier(email):
    words = set(email.lower().split())
    
    log_prob_spam = 0.0
    log_prob_ham = 0.0
    
    total_spam_words = class_freq['spam'] + 2  # Laplace smoothing denominator
    total_ham_words = class_freq['ham'] + 2
    
    for word in words:
        if word in word_freq:
            # Laplace smoothing: add 1 to count
            spam_count = word_freq[word]['spam'] + 1
            ham_count = word_freq[word]['ham'] + 1
        
        else:
            # Unknown word: smoothing only
            spam_count = 1
            ham_count = 1
        
        # Use log to prevent underflow with many words
        log_prob_spam += np.log(spam_count / total_spam_words)
        log_prob_ham += np.log(ham_count / total_ham_words)
    
    total_emails = class_freq['spam'] + class_freq['ham']
    prior_spam = class_freq['spam'] / total_emails
    prior_ham = class_freq['ham'] / total_emails
    
    log_prob_spam += np.log(prior_spam)
    log_prob_ham += np.log(prior_ham)
    
    max_log_prob = max(log_prob_spam, log_prob_ham)
    prob_spam = np.exp(log_prob_spam - max_log_prob)
    prob_ham = np.exp(log_prob_ham - max_log_prob)
    
    # Normalize
    proba = prob_spam / (prob_spam + prob_ham)
    
    label = "SPAM" if proba > 0.5 else "HAM"
    
    return {
        'Label': label, 
        'Probability': round(proba, 4),
        'Confidence': 'High' if abs(proba - 0.5) > 0.4 else 'Medium' if abs(proba - 0.5) > 0.2 else 'Low'
    }
