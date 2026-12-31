# Observable examples

For a directory service that promises one result per physical file, give it
one file and two aliases. Ask the public listing operation for results. Expect
one result with all three paths. Next give it an independent file with the same
contents. Expect two results. This distinguishes identity from equality.

Do not inspect a private index or count internal method calls. A fresh process
reading the same directory should answer the same question. Test that separately
if restart behavior is part of the agreement.
