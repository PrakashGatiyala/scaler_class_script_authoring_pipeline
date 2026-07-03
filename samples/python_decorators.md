# Class script — Python Decorators

*Audience 50% beginner / 50% advanced · 60 min · content/code 50/50 · brief: `python_decorators`*

**Faithfulness self-check:** PASS

## Opening & framing  _(content, 4 min)_

Decorators look like magic the first time you see `@something` above a function, and then they look obvious forever after. Today we're going to earn that 'obvious'. We'll build up from one idea you already have — functions are just objects — to closures, to writing your own decorator by hand, to decorators that take arguments, and finally to the `functools` tools that make them behave. By the end, `@` will read as 'wrap this'.

## Functions as first-class objects  _(code, 15 min)_

Everything about decorators falls out of one fact: in Python, a function is just an object. You can put it in a variable, stick it in a list, pass it to another function, and return it from one. Nothing special happens until you add `()` to call it. Hold that distinction — `greet` is the function object, `greet()` is the result of calling it — because decorators live entirely in the space *before* the parentheses.

```python
def greet(name):
    return f'Hello, {name}!'

say = greet            # no parentheses: 'say' now IS the function
print(say('Ada'))      # -> Hello, Ada!

def call_twice(fn, arg):     # a function that takes a function
    return fn(arg) + ' ' + fn(arg)

print(call_twice(greet, 'Ada'))   # -> Hello, Ada! Hello, Ada!
```
- Assign a function to a variable WITHOUT calling it (no parentheses)
- Pass the function object into another function
- Note the difference between `greet` (object) and `greet()` (call result)

> **Checkpoint (question):** What's the difference between `x = greet` and `x = greet('Ada')`?
>
> _Expected:_ `x = greet` makes x refer to the function object itself (callable later); `x = greet('Ada')` calls it now and stores the returned string.

_Why this: The object-vs-call distinction is the one thing beginners miss; everything later depends on it, so it gets its own concrete demo._

→ If we can pass and return functions, we can write a function that *builds* a new function on the fly. That building block is the closure.

## Closures  _(code, 15 min)_

A **closure** is an inner function that remembers variables from the function that created it, even after that outer function has returned. That 'remembering' is the whole trick behind decorators: the inner function carries the original function along with it. Watch how `make_multiplier` hands back a brand-new function that has captured `n`.

```python
def make_multiplier(n):
    def multiply(x):        # inner function...
        return x * n        # ...remembers 'n' from the enclosing scope
    return multiply         # return the function object (no call)

triple = make_multiplier(3)   # n is captured as 3
double = make_multiplier(2)   # a separate closure, n captured as 2
print(triple(10), double(10)) # -> 30 20
```
- Define an inner function that uses a variable from the outer function
- Return the inner function (don't call it)
- Each call to the outer function captures its own value of `n`

> **Checkpoint (exercise):** After `triple = make_multiplier(3)`, where does the value `3` live, and why is `triple(10)` able to use it?
>
> _Expected:_ It's captured in the closure of the returned `multiply` function; `multiply` keeps a reference to the enclosing `n`, so it's still available when called later.

_Why this: Closures are the mechanism; showing two independent closures (triple/double) makes 'it remembers its own n' click before we name the decorator pattern._

→ A decorator is just this pattern with a specific shape: the outer function takes a *function*, and the inner one wraps it. Let's write one.

## Writing your first decorator  _(content, 8 min)_

Now the payoff. A **decorator** is a function that takes a function and returns a new function that usually calls the original plus a little extra. The `@name` line above a `def` is pure syntax sugar: `@log` is exactly `greet = log(greet)`. Here's a `log` decorator whose wrapper prints around the real call. `*args, **kwargs` just means 'forward whatever arguments came in', so the wrapper works for any function.

```python
def log(fn):
    def wrapper(*args, **kwargs):
        print(f'calling {fn.__name__}')
        result = fn(*args, **kwargs)
        print(f'{fn.__name__} returned {result!r}')
        return result
    return wrapper

@log                      # same as: greet = log(greet)
def greet(name):
    return f'Hello, {name}!'

greet('Ada')
# calling greet
# greet returned 'Hello, Ada!'
```

Read it top to bottom once and the `@` stops being magic: it's 'replace the function with a wrapped version'.

> **Checkpoint (question):** Rewrite `@log` above `def greet(...)` as an equivalent line without the `@` syntax.
>
> _Expected:_ `greet = log(greet)` (placed after the original `def greet`).

_Why this: Stating `@log == greet = log(greet)` explicitly is the sentence that makes decorators demystify; `*args, **kwargs` is introduced as 'forward everything'._

→ This wraps a function, but the decorator itself takes no options. What if we want `@repeat(3)`? That needs one more layer.

## Decorators that take arguments  _(content, 8 min)_

To pass options to a decorator — `@repeat(3)` — you add one more layer: a function that takes the *arguments* and returns a *decorator*. So it's three nested functions: the factory takes `times`, the decorator takes the function, and the wrapper does the work. It reads like an onion, but each layer has one job.

```python
def repeat(times):                 # 1) factory: takes the argument
    def decorator(fn):             # 2) the actual decorator
        def wrapper(*args, **kwargs):
            for _ in range(times):  # uses the captured 'times'
                result = fn(*args, **kwargs)
            return result
        return wrapper
    return decorator

@repeat(3)                          # repeat(3) returns 'decorator'
def ping():
    print('ping')
ping()   # prints ping three times
```

The mental model: `@repeat(3)` *calls* `repeat(3)` first, and whatever it returns is used as the decorator.

> **Checkpoint (exercise):** Why does `@repeat(3)` need three levels of function, while `@log` needed only two?
>
> _Expected:_ The extra outer level captures the argument (`times`); `@repeat(3)` is called to produce a decorator, which then wraps the function — one layer per job: arg, function, call.

_Why this: The 'factory returns a decorator' onion is the step people trip on; labeling each layer's single job keeps 50/50 audiences with us._

→ One problem remains: our wrappers have quietly replaced the original function's name and docstring. `functools` fixes that.

## functools.wraps and stdlib decorators  _(content, 7 min)_

Two loose ends. First, wrappers lie about their identity: after `@log`, `greet.__name__` is `'wrapper'` and the docstring is gone, which breaks debugging and tools. The fix is one line — decorate the wrapper with `@functools.wraps(fn)`, which copies the original's name, docstring, and metadata across. Always add it. Second, you rarely write decorators from scratch, because the standard library ships great ones: `@functools.lru_cache` memoizes expensive pure functions, `@property` turns a method into a computed attribute, `@staticmethod`/`@classmethod` change how methods receive their first argument, and `@dataclass` generates `__init__`/`__repr__` for you. Same idea every time — 'wrap this to add behavior' — which is why recognizing the pattern matters more than memorizing any one decorator.

> **Checkpoint (question):** After applying a decorator, `myfunc.__name__` prints `'wrapper'`. What's the one-line fix and what does it do?
>
> _Expected:_ Add `@functools.wraps(fn)` on the wrapper; it copies the original function's `__name__`, `__doc__`, and other metadata onto the wrapper.

_Why this: `functools.wraps` is the one habit that separates toy decorators from real ones; ending on stdlib decorators shows the pattern is everywhere._

→ That's the full mental model, from first-class functions to production-ready decorators. Let's recap.

## Recap & next steps  _(content, 3 min)_

The whole arc: functions are objects you can pass around and return; a closure is an inner function that remembers its enclosing variables; a decorator is just a function that takes a function and returns a wrapped one; `@deco` is sugar for `f = deco(f)`; arguments add one more layer (a factory that returns a decorator); and `functools.wraps` keeps the wrapper honest. Next time we'll use these for real: caching with `lru_cache`, timing, and a tiny retry decorator. Homework: write a `@timed` decorator that prints how long a function took.
