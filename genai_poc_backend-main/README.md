# Installation
- Install UV  
```curl -LsSf https://astral.sh/uv/install.sh | sh```  

- Install dependencies and setup environment  
```uv sync```

- Activate Environment  
```source .venv/bin/activate```


# Celery
- run celery workers

```celery -A app.workers.celery_workers worker --loglevel=INFO --pool=threads```

# Fast API 
- run Fast API server

``` uvicorn main:app ```

