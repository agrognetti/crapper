from crapper.languages.kotlin import functions_in_source


def _rows(source, path="src/demo/Main.kt"):
    return [(fn.namespace, fn.name, fn.complexity) for fn in functions_in_source(source, path, "/proj")]


def test_decisions_are_counted_like_the_other_languages():
    source = """
package demo.core

fun choose(x: Int, ready: Boolean, y: String?): Int {
    if (x > 0 && x < 10) {
        return 1
    } else if (x == 0 || ready) {
        return 0
    }
    for (i in 0..x) { println(i) }
    while (ready) { break }
    do { println(x) } while (ready)
    try { println(x) } catch (e: Exception) { println(e) }
    val n = when (x) {
        1 -> 1
        2 -> 2
        else -> 3
    }
    return y?.length ?: n
}
"""
    assert _rows(source) == [("demo.core", "choose", 14)]


def test_non_null_assertion_is_not_a_decision_but_safe_call_is():
    source = """
package demo

fun asserted(a: String?) = a!!.length
fun chained(a: String?) = a?.length
"""
    assert _rows(source) == [("demo", "asserted", 1), ("demo", "chained", 2)]


def test_functions_with_a_body_in_every_kind_of_owner():
    source = """
package demo.model

interface Shape {
    fun area(): Double
    fun describe(): String { return "shape" }
}

abstract class Base {
    abstract fun run()
    fun go() = 1
}

expect fun platform(): String

class Box {
    fun open(flag: Boolean) = if (flag) 1 else 0

    companion object {
        fun make() = Box()
    }

    class Inner {
        fun tick() {}
    }
}

object Registry {
    fun find(id: Int) = id
}

fun String.shout() = this

suspend fun load() {}

@Composable
fun Screen() {}
"""
    assert _rows(source) == [
        ("demo.model.Shape", "describe", 1),
        ("demo.model.Base", "go", 1),
        ("demo.model.Box", "open", 2),
        ("demo.model.Box", "make", 1),
        ("demo.model.Box.Inner", "tick", 1),
        ("demo.model.Registry", "find", 1),
        ("demo.model", "shout", 1),
        ("demo.model", "load", 1),
        ("demo.model", "Screen", 1),
    ]


def test_local_functions_lambdas_and_objects_count_inside_their_owner():
    source = """
package demo

class Host(val a: Int) {
    init { if (a > 0) println(a) }

    constructor() : this(1) { if (a > 5) println(a) }

    val v: Int
        get() { if (a > 1) return 1; return 0 }

    fun work(items: List<Int>): Int {
        fun helper(n: Int) = if (n > 0) 1 else 0
        val f = { n: Int -> if (n > 1) 1 else 0 }
        val o = object : Runnable {
            override fun run() { if (a > 2) println(a) }
        }
        return items.sumOf { helper(it) }
    }
}
"""
    assert _rows(source) == [("demo.Host", "work", 4)]


def test_function_without_a_package_is_namespaced_by_its_file():
    assert _rows("fun main() {}\n", "src/ui/Main.kt") == [("ui.Main", "main", 1)]
    assert _rows("class A { fun f() {} }\n", "src/ui/Main.kt") == [("ui.Main.A", "f", 1)]


def test_function_records_its_lines():
    source = "package demo\n\nfun a() {\n    println(1)\n}\n"
    (fn,) = functions_in_source(source, "src/demo/Main.kt", "/proj")
    assert (fn.start_line, fn.end_line, fn.language) == (3, 5, "kotlin")


def test_annotated_function_types_do_not_swallow_the_functions_after_them():
    source = """
package demo

@Composable
fun Screen(
    content: @Composable () -> Unit,
    row: @Composable (onRetry: () -> Unit) -> Unit = { if (it != null) retry() },
    both: @A @B(1) suspend (Int) -> Unit,
    maybe: (@Composable () -> Unit)? = null,
    list: List<@Composable () -> Unit>,
) {
    if (ready) content()
}

val slot: @Composable () -> Unit = {}

@Preview
@Composable
private fun ScreenPreview() {
    if (ready) Screen()
}
"""
    assert _rows(source) == [("demo", "Screen", 3), ("demo", "ScreenPreview", 2)]


def test_blanking_an_annotation_keeps_the_line_numbers():
    source = 'package demo\n\nfun a(c: @Ann("ñ") () -> Unit) {\n}\n\nfun b() {}\n'
    first, second = functions_in_source(source, "src/demo/Main.kt", "/proj")
    assert (first.start_line, first.end_line) == (3, 4)
    assert (second.start_line, second.end_line) == (6, 6)
    assert (first.name, second.name) == ("a", "b")


def test_incomplete_parse_is_reported_on_stderr(capsys):
    functions_in_source("fun a( {\n", "src/demo/Broken.kt", "/proj")
    err = capsys.readouterr().err
    assert "src/demo/Broken.kt" in err
    assert "scores may be too low" in err


def test_complete_parse_is_silent(capsys):
    functions_in_source("fun a() {}\n", "src/demo/Main.kt", "/proj")
    assert capsys.readouterr().err == ""


def test_annotation_with_arguments_before_a_declaration_is_left_alone(capsys):
    source = """
package demo

data class Req(
    @SerialName("system_instruction")
    val system: String? = null,
    @Json(name = "n")
    val n: Int = 0,
)

fun use(r: Req) = if (r.n > 0) 1 else 0
"""
    assert _rows(source) == [("demo", "use", 2)]
    assert capsys.readouterr().err == ""
