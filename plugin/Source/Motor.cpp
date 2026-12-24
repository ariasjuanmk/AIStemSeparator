#include "Motor.h"

static const juce::String direccion = "http://127.0.0.1:8791";

Motor::Motor() : juce::Thread ("Motor de stems")   { startThread(); }
Motor::~Motor()                                    { signalThreadShouldExit(); notify(); stopThread (8000); }

juce::File Motor::lanzador()
{
   #if JUCE_WINDOWS
    return juce::File (juce::WindowsRegistry::getValue ("HKEY_LOCAL_MACHINE\\Software\\AIStemsSeparator\\Lanzador",
                                                       "C:\\Program Files\\AI Stems Separator\\AI Stems Separator.exe"));
   #else
    return juce::File (juce::SystemStats::getEnvironmentVariable ("AISTEMS_LANZADOR", "/no-instalado"));
   #endif
}

bool Motor::instalado() const         { return lanzador().existsAsFile(); }
bool Motor::abrirAplicacion()         { return instalado() && lanzador().startAsProcess(); }

bool Motor::arrancar()
{
    if (! instalado() || ! lanzador().startAsProcess ("--motor"))
        return false;

    const juce::ScopedLock l (candado);
    arranque = juce::Time::getMillisecondCounter();
    actual.arrancando = true;
    return true;
}

Motor::Estado Motor::estado() const                 { const juce::ScopedLock l (candado); return actual; }
juce::Array<Motor::Familia> Motor::familias() const { const juce::ScopedLock l (candado); return catalogo; }
juce::StringArray Motor::online() const             { const juce::ScopedLock l (candado); return soloOnline; }
juce::StringPairArray Motor::archivos() const       { const juce::ScopedLock l (candado); return listos; }

void Motor::restaurarArchivos (const juce::StringPairArray& a)
{
    const juce::ScopedLock l (candado);
    listos = a;
}

void Motor::separar (const juce::File& archivo, const juce::StringArray& stems, const juce::String& calidad)
{
    {
        const juce::ScopedLock l (candado);
        entrada = archivo;
        pedidos = stems;
        calidadPedida = calidad;
        listos.clear();
        actual.error.clear();
        actual.avisos.clear();
        actual.avance = 0;
        actual.etapa = "Enviando el audio al motor";
        actual.detalle.clear();
    }
    enCurso = true;
    hayPedido = true;
    notify();
}

void Motor::cancelar()   { hayCancelacion = true; notify(); }

juce::var Motor::pedir (const juce::String& ruta, const juce::StringPairArray& parametros,
                        const juce::MemoryBlock* cuerpo, int* codigo)
{
    auto url = juce::URL (direccion + ruta).withParameters (parametros);
    if (cuerpo != nullptr)
        url = url.withPOSTData (*cuerpo);

    int estadoHttp = 0;
    const auto base = juce::URL::InputStreamOptions (juce::URL::ParameterHandling::inAddress).withStatusCode (&estadoHttp);
    const auto opciones = cuerpo != nullptr
        ? base.withConnectionTimeoutMs (60000).withHttpRequestCmd ("POST").withExtraHeaders ("Content-Type: application/octet-stream")
        : base.withConnectionTimeoutMs (3000);

    auto flujo = url.createInputStream (opciones);
    if (codigo != nullptr)
        *codigo = estadoHttp;
    return flujo != nullptr ? juce::JSON::parse (flujo->readEntireStreamAsString()) : juce::var();
}

void Motor::consultar()
{
    const auto e = pedir ("/estado");
    const bool es = e["app"].toString() == "separador-stems";

    if (es && familias().isEmpty())
    {
        const auto c = pedir ("/catalogo");
        juce::Array<Familia> nuevas;
        if (auto* lista = c["familias"].getArray())
            for (auto& f : *lista)
            {
                Familia fam { f[0].toString(), f[1].toString(), {} };
                if (auto* stems = f[2].getArray())
                    for (auto& s : *stems)
                        fam.stems.add ({ s[0].toString(), s[1].toString() });
                nuevas.add (fam);
            }
        juce::StringArray conexion;
        if (auto* lista = c["online"].getArray())
            for (auto& x : *lista)
                conexion.add (x.toString());

        const juce::ScopedLock l (candado);
        catalogo = nuevas;
        soloOnline = conexion;
    }

    juce::StringPairArray nuevos;
    const bool mio = es && miTrabajo >= 0 && (int) e["trabajo"] == miTrabajo;
    if (mio)
    {
        const auto a = pedir ("/archivos");
        if ((int) a["trabajo"] == miTrabajo)
            if (auto* o = a["archivos"].getDynamicObject())
                for (auto& p : o->getProperties())
                    nuevos.set (p.name.toString(), p.value.toString());
    }

    const juce::ScopedLock l (candado);
    actual.conectado = es;
    if (es)
        actual.arrancando = false;
    else if (actual.arrancando && juce::Time::getMillisecondCounter() - arranque > 20 * 60 * 1000)
        actual.arrancando = false;
    if (! es)
        return;

    actual.placa = e["placa"].isVoid() ? juce::String ("...") : e["placa"].toString();
    actual.tieneClave = (bool) e["clave"];
    actual.fase = e["fase"].toString();
    actual.ocupado = actual.fase == "trabajando" || actual.fase == "detectando";

    if (mio)
    {
        actual.etapa = e["etapa"].toString();
        actual.detalle = e["detalle"].toString();
        actual.avance = (double) e["avance"];
        actual.transcurrido = (int) e["transcurrido"];
        actual.avisos.clear();
        if (auto* lista = e["avisos"].getArray())
            for (auto& x : *lista)
                actual.avisos.add (x.toString());
        if (nuevos.size() > 0)
            listos = nuevos;
        if (! actual.ocupado)
        {
            if (actual.fase == "error")
                actual.error = e["error"].toString();
            else if (actual.fase == "cancelado")
                actual.error = "Cancelado";
            enCurso = false;
        }
    }
    else if (miTrabajo >= 0 && enCurso && ! hayPedido)
    {
        actual.error = juce::String::fromUTF8 ("El motor pasó a otro trabajo.");
        enCurso = false;
    }
}

void Motor::run()
{
    while (! threadShouldExit())
    {
        if (hayPedido.exchange (false))
        {
            juce::File archivo; juce::StringPairArray q;
            {
                const juce::ScopedLock l (candado);
                archivo = entrada;
                q.set ("nombre", archivo.getFileName());
                q.set ("stems", pedidos.joinIntoString (","));
                q.set ("formato", "wav");
                q.set ("calidad", calidadPedida);
            }
            juce::MemoryBlock datos;
            int codigo = 0;
            juce::var r;
            if (archivo.loadFileAsData (datos))
                r = pedir ("/separar", q, &datos, &codigo);

            if (codigo == 200 && r.hasProperty ("trabajo"))
                miTrabajo = (int) r["trabajo"];
            else
            {
                const juce::ScopedLock l (candado);
                actual.error = r["error"].toString().isNotEmpty() ? r["error"].toString()
                                                                  : juce::String ("No se pudo enviar el audio al motor.");
                enCurso = false;
            }
        }
        if (hayCancelacion.exchange (false))
        {
            const juce::MemoryBlock vacio ("x", 1);
            pedir ("/cancelar", {}, &vacio);
        }
        consultar();
        wait (700);
    }
}
