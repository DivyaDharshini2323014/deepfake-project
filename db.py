"""MongoDB database module for storing predictions and user sessions"""
import os
from datetime import datetime
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import ServerSelectionTimeoutError
import logging

logger = logging.getLogger(__name__)

# Default MongoDB URI - can be overridden via environment variable
MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017/')
DB_NAME = os.environ.get('MONGO_DB_NAME', 'deepfake_detector')


class MongoDBConnection:
    """MongoDB connection and operations handler"""
    
    _instance = None
    _client = None
    _db = None
    
    def __new__(cls):
        """Singleton pattern to maintain single connection"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize MongoDB connection"""
        if self._client is None:
            try:
                self._client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
                # Test connection
                self._client.admin.command('ping')
                self._db = self._client[DB_NAME]
                logger.info(f"Connected to MongoDB: {DB_NAME}")
                self._init_collections()
            except ServerSelectionTimeoutError:
                logger.error(f"Failed to connect to MongoDB at {MONGO_URI}")
                raise
    
    def _init_collections(self):
        """Initialize collections with indexes"""
        # Predictions collection
        predictions = self._db['predictions']
        predictions.create_index([('timestamp', DESCENDING)])
        predictions.create_index([('filename', ASCENDING)])
        predictions.create_index([('label', ASCENDING)])
        
        # Users collection
        users = self._db['users']
        users.create_index([('username', ASCENDING)], unique=True)
        
        logger.info("Database indexes created")
    
    def get_db(self):
        """Get database instance"""
        return self._db
    
    def save_prediction(self, filename, label, score, explanation, user=None):
        """
        Save prediction to database
        
        Args:
            filename: Original filename
            label: Prediction label (Fake/Real)
            score: Confidence score (0-1)
            explanation: Human-readable explanation
            user: Username (optional)
        """
        prediction = {
            'filename': filename,
            'label': label,
            'score': float(score),
            'explanation': explanation,
            'timestamp': datetime.utcnow(),
            'user': user
        }
        result = self._db['predictions'].insert_one(prediction)
        return str(result.inserted_id)
    
    def get_predictions(self, limit=20, label=None, user=None):
        """
        Retrieve predictions with optional filtering
        
        Args:
            limit: Maximum number of results
            label: Filter by label (Fake/Real)
            user: Filter by username
            
        Returns:
            List of predictions sorted by newest first
        """
        query = {}
        if label:
            query['label'] = label
        if user:
            query['user'] = user
        
        predictions = list(
            self._db['predictions']
            .find(query)
            .sort('timestamp', DESCENDING)
            .limit(limit)
        )
        
        # Convert ObjectId to string for JSON serialization
        for pred in predictions:
            pred['_id'] = str(pred['_id'])
        
        return predictions
    
    def get_prediction_stats(self):
        """Get prediction statistics"""
        pipeline = [
            {
                '$group': {
                    '_id': '$label',
                    'count': {'$sum': 1},
                    'avg_score': {'$avg': '$score'}
                }
            }
        ]
        stats = list(self._db['predictions'].aggregate(pipeline))
        return stats
    
    def create_user(self, username):
        """Create a new user session"""
        user_doc = {
            'username': username,
            'created_at': datetime.utcnow(),
            'predictions_count': 0
        }
        result = self._db['users'].insert_one(user_doc)
        return str(result.inserted_id)
    
    def user_exists(self, username):
        """Check if user exists"""
        return self._db['users'].find_one({'username': username}) is not None
    
    def close(self):
        """Close database connection"""
        if self._client:
            self._client.close()
            logger.info("MongoDB connection closed")


def get_mongo_db():
    """Get MongoDB connection singleton"""
    return MongoDBConnection()
