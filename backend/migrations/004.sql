-- A failed inference must never be presented as a completed review.
ALTER TABLE forge.matches ADD COLUMN IF NOT EXISTS review_error text;
ALTER TABLE forge.matches ADD COLUMN IF NOT EXISTS reviewer text;
UPDATE forge.matches SET reviewed_at=NULL,review_error='model_error'
 WHERE method='candidate' AND decision='review' AND reviewed_at IS NOT NULL AND review_error IS NULL;
