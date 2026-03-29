import time

def timer(func):
    def wrapper(*args, **kwargs):

        time_start = time.time()
        print(f"\n-----The START of our function: {func.__name__}.\n")

        res = func(*args, **kwargs)
        for item in res:
            yield item

        time_finish = time.time()
        print(f"\n-----The END of our function. \n     You spent {time_finish - time_start: .6f} sec.")

    return wrapper