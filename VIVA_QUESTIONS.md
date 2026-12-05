# Joel - three viva questions with answers

**Q1. Why did you use TF-IDF and Logistic Regression instead of a large language model?**  
TF-IDF converts documents into weighted word and bigram features. Logistic Regression learns a boundary between four labels using those features. It is fast, easy to reproduce and interpretable enough for a small academic project. It is **not** able to understand all contexts, authorizations, encoded attacks, or novel prompt-injection strategies.

**Q2. What are a false positive and false negative in your security model? Which is more important?**  
A *false positive* is a normal message incorrectly predicted as an attack, making the system flag or block a legitimate message. A *false negative* is an attack message incorrectly predicted as normal, letting a suspicious prompt pass screening. Both matter: false negatives can increase risk, whereas false positives damage usability. We report normal-as-attack false-positive rate separately from attack-as-normal false-negative rate. Other incorrect attack-type predictions also appear in our confusion matrix.

**Q3. How did you make training and evaluation fair, and why isn't accuracy alone enough?**  
I removed duplicate messages before splitting, checked for conflicting labels, and used an 80/20 **stratified** train/test split with random seed 42. The vectorizer and classifier are inside a pipeline so TF-IDF is fit **only on training data**. I evaluated the separate test set using class-level precision/recall/F1, a confusion matrix, and FPR/FNR. Since our data is small, synthetic and in one language, these scores measure only this test set. We need separate human-written examples and backend controls before stronger security claims.
